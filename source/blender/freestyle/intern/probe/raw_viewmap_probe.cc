#include <algorithm>
#include <array>
#include <cmath>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <map>
#include <memory>
#include <sstream>
#include <string>
#include <vector>

#include "BKE_global.h"
#include "FRS_freestyle.h"

#include "FreestyleLog.h"

#include "../geometry/Geom.h"
#include "../geometry/FastGrid.h"
#include "../scene_graph/IndexedFaceSet.h"
#include "../scene_graph/NodeGroup.h"
#include "../scene_graph/NodeShape.h"
#include "../view_map/FEdgeXDetector.h"
#include "../view_map/Silhouette.h"
#include "../view_map/ViewMap.h"
#include "../view_map/ViewMapBuilder.h"
#include "../winged_edge/Nature.h"
#include "../winged_edge/WEdge.h"
#include "../winged_edge/WXEdgeBuilder.h"

namespace fs = std::filesystem;

extern "C" {
Global G = {};
FreestyleGlobals g_freestyle = {};
}

namespace FreestyleProbe {

using Freestyle::FEdge;
using Freestyle::FEdgeXDetector;
using Freestyle::FastGrid;
using Freestyle::IndexedFaceSet;
using Freestyle::Nature::BORDER;
using Freestyle::Nature::CREASE;
using Freestyle::Nature::EDGE_MARK;
using Freestyle::Nature::EdgeNature;
using Freestyle::Nature::MATERIAL_BOUNDARY;
using Freestyle::Nature::RIDGE;
using Freestyle::Nature::SILHOUETTE;
using Freestyle::Nature::SUGGESTIVE_CONTOUR;
using Freestyle::Nature::VALLEY;
using Freestyle::NodeGroup;
using Freestyle::NodeShape;
using Freestyle::SVertex;
using Freestyle::ViewEdge;
using Freestyle::ViewMap;
using Freestyle::ViewMapBuilder;
using Freestyle::WShape;
using Freestyle::WingedEdge;
using Freestyle::WXEdgeBuilder;
using Freestyle::Geometry::Vec3f;
using Freestyle::Geometry::Vec3r;
using real = Freestyle::real;

constexpr int kViewportWidth = 512;
constexpr int kViewportHeight = 512;
constexpr double kPi = 3.14159265358979323846;

struct ProbeConfig {
  fs::path out_dir = "freestyle_probe_out";
  bool enable_qi = true;
  enum class SceneKind {
    Cube,
    Occlusion,
  };
  SceneKind scene = SceneKind::Cube;
};

struct ObjMesh {
  std::string name;
  std::vector<Vec3f> vertices;
  std::vector<std::array<unsigned, 3>> triangles;
};

struct CubeSpec {
  Vec3f center;
  float half_extent;
  Freestyle::Id id;
  std::string name;
};

struct NatureLabel {
  EdgeNature bit;
  const char *label;
};

const NatureLabel kNatureLabels[] = {
    {SILHOUETTE, "silhouette"},
    {BORDER, "border"},
    {CREASE, "crease"},
    {RIDGE, "ridge"},
    {VALLEY, "valley"},
    {SUGGESTIVE_CONTOUR, "suggestive_contour"},
    {MATERIAL_BOUNDARY, "material_boundary"},
    {EDGE_MARK, "edge_mark"},
};

static std::string nature_string(EdgeNature nature)
{
  if (nature == 0) {
    return "none";
  }

  std::ostringstream os;
  bool first = true;
  for (const NatureLabel &entry : kNatureLabels) {
    if ((nature & entry.bit) == 0) {
      continue;
    }
    if (!first) {
      os << "|";
    }
    os << entry.label;
    first = false;
  }
  return os.str();
}

static void ensure_dir(const fs::path &dir)
{
  std::error_code ec;
  fs::create_directories(dir, ec);
  if (ec) {
    throw std::runtime_error("failed to create output directory: " + dir.string());
  }
}

static const std::array<std::array<float, 3>, 8> kBaseCubeVerts = {{
    {{-1.0f, -1.0f, -1.0f}},
    {{1.0f, -1.0f, -1.0f}},
    {{1.0f, 1.0f, -1.0f}},
    {{-1.0f, 1.0f, -1.0f}},
    {{-1.0f, -1.0f, 1.0f}},
    {{1.0f, -1.0f, 1.0f}},
    {{1.0f, 1.0f, 1.0f}},
    {{-1.0f, 1.0f, 1.0f}},
}};

static const std::array<std::array<unsigned, 3>, 12> kCubeTriangles = {{
    {{4, 5, 6}},
    {{4, 6, 7}},
    {{0, 3, 2}},
    {{0, 2, 1}},
    {{0, 4, 7}},
    {{0, 7, 3}},
    {{1, 2, 6}},
    {{1, 6, 5}},
    {{3, 7, 6}},
    {{3, 6, 2}},
    {{0, 1, 5}},
    {{0, 5, 4}},
}};

static const std::array<std::array<float, 3>, 12> kCubeFaceNormals = {{
    {{0.0f, 0.0f, 1.0f}},
    {{0.0f, 0.0f, 1.0f}},
    {{0.0f, 0.0f, -1.0f}},
    {{0.0f, 0.0f, -1.0f}},
    {{-1.0f, 0.0f, 0.0f}},
    {{-1.0f, 0.0f, 0.0f}},
    {{1.0f, 0.0f, 0.0f}},
    {{1.0f, 0.0f, 0.0f}},
    {{0.0f, 1.0f, 0.0f}},
    {{0.0f, 1.0f, 0.0f}},
    {{0.0f, -1.0f, 0.0f}},
    {{0.0f, -1.0f, 0.0f}},
}};

static std::unique_ptr<IndexedFaceSet> make_cube_ifs(const CubeSpec &cube, ObjMesh *obj_mesh)
{
  constexpr unsigned num_faces = kCubeTriangles.size();
  constexpr unsigned vertices_size = kBaseCubeVerts.size() * 3;
  constexpr unsigned normals_size = num_faces * 9;
  constexpr unsigned index_size = num_faces * 3;

  std::array<float, vertices_size> verts = {};
  for (size_t i = 0; i < kBaseCubeVerts.size(); ++i) {
    verts[i * 3 + 0] = cube.center[0] + cube.half_extent * kBaseCubeVerts[i][0];
    verts[i * 3 + 1] = cube.center[1] + cube.half_extent * kBaseCubeVerts[i][1];
    verts[i * 3 + 2] = cube.center[2] + cube.half_extent * kBaseCubeVerts[i][2];
  }

  auto *vertices = new float[vertices_size];
  std::copy(verts.begin(), verts.end(), vertices);

  auto *normals = new float[normals_size];
  auto *num_vertices_per_face = new unsigned[num_faces];
  auto *face_style = new IndexedFaceSet::TRIANGLES_STYLE[num_faces];
  auto *face_edge_marks = new IndexedFaceSet::FaceEdgeMark[num_faces];
  auto *vindices = new unsigned[index_size];
  auto *nindices = new unsigned[index_size];

  for (unsigned face = 0; face < num_faces; ++face) {
    num_vertices_per_face[face] = 3;
    face_style[face] = IndexedFaceSet::TRIANGLES;
    face_edge_marks[face] = 0;

    for (unsigned corner = 0; corner < 3; ++corner) {
      const unsigned normal_index = face * 9 + corner * 3;
      const unsigned index_index = face * 3 + corner;
      normals[normal_index + 0] = kCubeFaceNormals[face][0];
      normals[normal_index + 1] = kCubeFaceNormals[face][1];
      normals[normal_index + 2] = kCubeFaceNormals[face][2];
      vindices[index_index] = kCubeTriangles[face][corner] * 3;
      nindices[index_index] = (face * 3 + corner) * 3;
    }
  }

  auto ifs = std::make_unique<IndexedFaceSet>(vertices,
                                              vertices_size,
                                              normals,
                                              normals_size,
                                              nullptr,
                                              0,
                                              nullptr,
                                              0,
                                              num_faces,
                                              num_vertices_per_face,
                                              face_style,
                                              face_edge_marks,
                                              vindices,
                                              index_size,
                                              nindices,
                                              index_size,
                                              nullptr,
                                              0,
                                              nullptr,
                                              0,
                                              0);
  ifs->setId(cube.id);
  ifs->setName(cube.name);
  ifs->ComputeBBox();

  if (obj_mesh != nullptr) {
    obj_mesh->name = cube.name;
    obj_mesh->triangles.assign(kCubeTriangles.begin(), kCubeTriangles.end());
    obj_mesh->vertices.reserve(kBaseCubeVerts.size());
    for (size_t i = 0; i < kBaseCubeVerts.size(); ++i) {
      obj_mesh->vertices.emplace_back(
          verts[i * 3 + 0], verts[i * 3 + 1], verts[i * 3 + 2]);
    }
  }

  return ifs;
}

static const char *scene_name(ProbeConfig::SceneKind scene)
{
  switch (scene) {
    case ProbeConfig::SceneKind::Cube:
      return "cube";
    case ProbeConfig::SceneKind::Occlusion:
      return "occlusion";
  }
  return "unknown";
}

static void add_mesh_shape(NodeGroup &root, std::unique_ptr<IndexedFaceSet> ifs)
{
  auto *shape = new NodeShape;
  shape->AddRep(ifs.release());
  root.AddChild(shape);
}

static void build_scene(ProbeConfig::SceneKind scene,
                        NodeGroup &root,
                        std::vector<ObjMesh> &obj_meshes,
                        int &input_triangles)
{
  obj_meshes.clear();
  input_triangles = 0;

  auto add_cube = [&](const CubeSpec &cube) {
    ObjMesh mesh;
    std::unique_ptr<IndexedFaceSet> ifs = make_cube_ifs(cube, &mesh);
    add_mesh_shape(root, std::move(ifs));
    input_triangles += int(mesh.triangles.size());
    obj_meshes.push_back(std::move(mesh));
  };

  switch (scene) {
    case ProbeConfig::SceneKind::Cube:
      add_cube({Vec3f(0.0f, 0.0f, -5.0f), 1.0f, Freestyle::Id(1, 0), "probe_cube"});
      break;
    case ProbeConfig::SceneKind::Occlusion:
      add_cube({Vec3f(0.0f, 0.0f, -6.2f), 1.4f, Freestyle::Id(1, 0), "back_cube"});
      add_cube({Vec3f(0.85f, -0.45f, -4.3f), 0.8f, Freestyle::Id(2, 0), "front_cube"});
      break;
  }
}

static void write_camera_space_obj(const fs::path &path,
                                   ProbeConfig::SceneKind scene,
                                   const std::vector<ObjMesh> &obj_meshes)
{
  std::ofstream os(path);
  os << "# camera-space scene for freestyle raw probe\n";
  os << "# scene=" << scene_name(scene) << "\n";

  unsigned vertex_offset = 1;
  for (const ObjMesh &mesh : obj_meshes) {
    os << "o " << mesh.name << "\n";
    for (const Vec3f &v : mesh.vertices) {
      os << "v " << v[0] << " " << v[1] << " " << v[2] << "\n";
    }
    for (const std::array<unsigned, 3> &tri : mesh.triangles) {
      os << "f " << (tri[0] + vertex_offset) << " " << (tri[1] + vertex_offset) << " "
         << (tri[2] + vertex_offset) << "\n";
    }
    vertex_offset += mesh.vertices.size();
  }
}

static void write_svg_header(std::ofstream &os, int width, int height)
{
  os << "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"" << width << "\" height=\"" << height
     << "\" viewBox=\"0 0 " << width << " " << height << "\">\n";
  os << "<rect width=\"100%\" height=\"100%\" fill=\"white\" />\n";
}

static double svg_y(double y)
{
  return static_cast<double>(kViewportHeight) - y;
}

static void dump_raw_fedges_svg(ViewMap &view_map, const fs::path &path)
{
  std::ofstream os(path);
  write_svg_header(os, kViewportWidth, kViewportHeight);
  os << "<g stroke=\"black\" stroke-width=\"1\" fill=\"none\">\n";

  for (FEdge *edge : view_map.FEdges()) {
    const Vec3r &a = edge->vertexA()->point2D();
    const Vec3r &b = edge->vertexB()->point2D();
    os << "<line x1=\"" << a[0] << "\" y1=\"" << svg_y(a[1]) << "\" x2=\"" << b[0] << "\" y2=\""
       << svg_y(b[1]) << "\" data-nature=\"" << nature_string(edge->getNature()) << "\" />\n";
  }

  os << "</g>\n</svg>\n";
}

static void dump_raw_viewedges_svg(ViewMap &view_map, const fs::path &path)
{
  std::ofstream os(path);
  write_svg_header(os, kViewportWidth, kViewportHeight);
  os << "<g stroke=\"#0055cc\" stroke-width=\"2\" fill=\"none\">\n";

  for (ViewEdge *edge : view_map.ViewEdges()) {
    FEdge *fedge = edge->fedgeA();
    if (fedge == nullptr) {
      continue;
    }

    os << "<polyline points=\"";
    const Vec3r &start = fedge->vertexA()->point2D();
    os << start[0] << "," << svg_y(start[1]);
    while (fedge != nullptr) {
      const Vec3r &point = fedge->vertexB()->point2D();
      os << " " << point[0] << "," << svg_y(point[1]);
      if (fedge == edge->fedgeB()) {
        break;
      }
      fedge = fedge->nextEdge();
    }
    os << "\" data-nature=\"" << nature_string(edge->getNature()) << "\" />\n";
  }

  os << "</g>\n</svg>\n";
}

static void dump_stats(WingedEdge &winged_edge,
                       ViewMap &view_map,
                       ProbeConfig::SceneKind scene,
                       int input_triangles,
                       const fs::path &path)
{
  std::map<std::string, int> fedge_counts;
  std::map<std::string, int> viewedge_counts;

  for (FEdge *edge : view_map.FEdges()) {
    fedge_counts[nature_string(edge->getNature())]++;
  }
  for (ViewEdge *edge : view_map.ViewEdges()) {
    viewedge_counts[nature_string(edge->getNature())]++;
  }

  std::ofstream os(path);
  os << "scene=" << scene_name(scene) << "\n";
  os << "input_triangles=" << input_triangles << "\n";
  os << "wshape_count=" << winged_edge.getWShapes().size() << "\n";
  os << "winged_edge_retained_faces=" << winged_edge.getNumFaces() << "\n";

  int shape_index = 0;
  for (WShape *shape : winged_edge.getWShapes()) {
    os << "shape[" << shape_index << "].vertices=" << shape->getVertexList().size() << "\n";
    os << "shape[" << shape_index << "].edges=" << shape->getEdgeList().size() << "\n";
    os << "shape[" << shape_index << "].faces=" << shape->GetFaceList().size() << "\n";
    shape_index++;
  }

  os << "fedge_count=" << view_map.FEdges().size() << "\n";
  for (const auto &entry : fedge_counts) {
    os << "fedge_nature[" << entry.first << "]=" << entry.second << "\n";
  }

  os << "viewedge_count=" << view_map.ViewEdges().size() << "\n";
  for (const auto &entry : viewedge_counts) {
    os << "viewedge_nature[" << entry.first << "]=" << entry.second << "\n";
  }
}

static void set_identity_matrix(real matrix[4][4])
{
  for (int row = 0; row < 4; ++row) {
    for (int col = 0; col < 4; ++col) {
      matrix[row][col] = (row == col) ? 1.0 : 0.0;
    }
  }
}

static void set_perspective_projection(real projection[4][4], double fovy_radians, double aspect)
{
  const double near_plane = 0.1;
  const double far_plane = 100.0;
  const double f = 1.0 / std::tan(fovy_radians / 2.0);

  for (int row = 0; row < 4; ++row) {
    for (int col = 0; col < 4; ++col) {
      projection[row][col] = 0.0;
    }
  }

  // Input matrix is OpenGL-style column-major. This is the transpose of the usual row-major
  // perspective matrix so that SilhouetteGeomEngine receives the expected row-major form.
  projection[0][0] = f / aspect;
  projection[1][1] = f;
  projection[2][2] = (far_plane + near_plane) / (near_plane - far_plane);
  projection[2][3] = -1.0;
  projection[3][2] = (2.0 * far_plane * near_plane) / (near_plane - far_plane);
}

static ProbeConfig parse_args(int argc, char **argv)
{
  ProbeConfig config;

  for (int i = 1; i < argc; ++i) {
    const std::string arg = argv[i];
    if (arg == "--out-dir" && i + 1 < argc) {
      config.out_dir = argv[++i];
      continue;
    }
    if (arg == "--no-qi") {
      config.enable_qi = false;
      continue;
    }
    if (arg == "--scene" && i + 1 < argc) {
      const std::string scene = argv[++i];
      if (scene == "cube") {
        config.scene = ProbeConfig::SceneKind::Cube;
        continue;
      }
      if (scene == "occlusion") {
        config.scene = ProbeConfig::SceneKind::Occlusion;
        continue;
      }
      throw std::runtime_error("unknown scene: " + scene);
    }
    throw std::runtime_error("unknown argument: " + arg);
  }

  return config;
}

}  // namespace FreestyleProbe

int main(int argc, char **argv)
{
  using namespace FreestyleProbe;

  try {
    const ProbeConfig config = parse_args(argc, argv);
    ensure_dir(config.out_dir);

#ifdef FREESTYLE_LOG_ENABLE
    Freestyle::Log::init();
    Freestyle::Log::writeManifest([&](Freestyle::Log::JsonWriter &w) {
      w.key_string("blender_version", "3.6.23");
      w.key_string("source", "freestyle_raw_probe");
      w.key_string("scene", scene_name(config.scene));
      w.key_int("argc", argc);
      w.begin_array("argv");
      for (int i = 0; i < argc; ++i) {
        w.elem_string(argv[i]);
      }
      w.end_array();
    });
#endif

    std::cout << "stage: build input scene\n";
    NodeGroup root;
    std::vector<ObjMesh> obj_meshes;
    int input_triangles = 0;
    build_scene(config.scene, root, obj_meshes, input_triangles);
    root.UpdateBBox();

    std::cout << "stage: build winged edge\n";
    WXEdgeBuilder wx_builder;
    root.accept(wx_builder);
    std::unique_ptr<WingedEdge> winged_edge(wx_builder.getWingedEdge());

    if (winged_edge->getNumFaces() == 0) {
      throw std::runtime_error("winged-edge builder retained zero faces");
    }

    std::cout << "stage: detect feature edges\n";
    FEdgeXDetector detector;
    detector.setViewpoint(Vec3f(0.0f, 0.0f, 0.0f));
    detector.enableOrthographicProjection(false);
    detector.enableRidgesAndValleysFlag(false);
    detector.enableSuggestiveContours(false);
    detector.enableMaterialBoundaries(false);
    detector.enableFaceSmoothness(false);
    detector.processShapes(*winged_edge);

    real model_view[4][4];
    real projection[4][4];
    set_identity_matrix(model_view);
    set_perspective_projection(projection, 45.0 * kPi / 180.0, 1.0);

    const int viewport[4] = {0, 0, kViewportWidth, kViewportHeight};

    g_freestyle.viewpoint[0] = 0.0f;
    g_freestyle.viewpoint[1] = 0.0f;
    g_freestyle.viewpoint[2] = 0.0f;
    for (int row = 0; row < 4; ++row) {
      g_freestyle.viewport[row] = viewport[row];
      for (int col = 0; col < 4; ++col) {
        g_freestyle.mv[row][col] = static_cast<float>(model_view[row][col]);
        g_freestyle.proj[row][col] = static_cast<float>(projection[row][col]);
      }
    }

    std::cout << "stage: build view map\n";
    ViewMapBuilder view_map_builder;
    FastGrid grid;
    view_map_builder.setEnableQI(config.enable_qi);
    view_map_builder.setViewpoint(Vec3r(0.0, 0.0, 0.0));
    view_map_builder.setTransform(model_view, projection, viewport, 5.0, 1.0, 45.0 * kPi / 180.0);
    view_map_builder.setFrustum(0.1, 100.0);
    view_map_builder.setGrid(&grid);

    std::unique_ptr<ViewMap> view_map(view_map_builder.BuildViewMap(
        *winged_edge, ViewMapBuilder::ray_casting, 1.0e-6, root.bbox(), winged_edge->getNumFaces()));

    if (!view_map) {
      throw std::runtime_error("view-map build returned null");
    }
    view_map->setScene3dBBox(root.bbox());

    std::cout << "stage: write outputs\n";
    write_camera_space_obj(config.out_dir / "input_camera_space.obj", config.scene, obj_meshes);
    dump_raw_fedges_svg(*view_map, config.out_dir / "raw_fedges.svg");
    dump_raw_viewedges_svg(*view_map, config.out_dir / "raw_viewedges.svg");
    dump_stats(*winged_edge, *view_map, config.scene, input_triangles, config.out_dir / "stats.txt");

    std::cout << "wrote probe outputs to " << config.out_dir << "\n";
#ifdef FREESTYLE_LOG_ENABLE
    Freestyle::Log::shutdown();
#endif
    return 0;
  }
  catch (const std::exception &ex) {
    std::cerr << "freestyle raw probe failed: " << ex.what() << "\n";
#ifdef FREESTYLE_LOG_ENABLE
    Freestyle::Log::shutdown();
#endif
    return 1;
  }
}
