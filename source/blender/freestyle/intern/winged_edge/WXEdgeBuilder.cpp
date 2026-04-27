/* SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup freestyle
 * \brief Class inherited from WingedEdgeBuilder and designed to build a WX (WingedEdge + extended
 * info (silhouette etc...)) structure from a polygonal model
 */

#include "WXEdgeBuilder.h"
#include "WXEdge.h"

#include "BLI_sys_types.h"

#ifdef FREESTYLE_LOG_ENABLE
#  include "../probe/FreestyleLog.h"
#  include <algorithm>
#endif

namespace Freestyle {

#ifdef FREESTYLE_LOG_ENABLE
namespace {

/* Walk a fully-built WXShape and emit Stage 3 wxedge.* events.
 *
 * Called only when Freestyle::Log::enabled() is true. Emits exactly one
 * wxedge.shape_summary (Tier 1 counters), plus exemplar events
 * (wxedge.vertex_added, wxedge.edge_added, wxedge.face_added) for the
 * first kFs3Exemplars of each kind. */
constexpr size_t kFs3Exemplars = 20;

void fs_log_stage3(WXShape &shape, uint32_t shape_id)
{
  /* Emit shape_begin first so downstream events have shape_id context. */
  Freestyle::Log::write("wxedge", "shape_begin",
      [&](Freestyle::Log::JsonWriter &w) {
        w.key_uint("shape_id", shape_id);
        w.key_int("ob_id", shape.GetId());
        w.key_string("name", shape.getName());
      });

  std::vector<WVertex *> &vertices = shape.getVertexList();
  std::vector<WEdge *> &edges = shape.getEdgeList();
  std::vector<WFace *> &faces = shape.GetFaceList();

  /* Tier 1 counters. */
  uint64_t num_border = 0;
  uint64_t num_paired = 0;
  for (WEdge *e : edges) {
    WOEdge *aoe = e->GetaOEdge();
    if (aoe == nullptr) {
      continue;
    }
    WFace *fa = aoe->GetaFace();
    WFace *fb = aoe->GetbFace();
    if (fa == nullptr || fb == nullptr) {
      ++num_border;
    }
    else {
      ++num_paired;
    }
  }

  /* Vertex exemplars. */
  const size_t v_exemplar_count = std::min(kFs3Exemplars, vertices.size());
  for (size_t i = 0; i < v_exemplar_count; ++i) {
    WVertex *v = vertices[i];
    Geometry::Vec3f &p = v->GetVertex();
    const float pos[3] = {p[0], p[1], p[2]};
    Freestyle::Log::write("wxedge", "vertex_added",
        [&](Freestyle::Log::JsonWriter &w) {
          w.key_uint("shape_id", shape_id);
          w.key_int("vertex_id", v->GetId());
          w.key_float_array("position", pos, 3);
        });
  }

  /* Edge exemplars. */
  const size_t e_exemplar_count = std::min(kFs3Exemplars, edges.size());
  for (size_t i = 0; i < e_exemplar_count; ++i) {
    WEdge *e = edges[i];
    WOEdge *aoe = e->GetaOEdge();
    WVertex *va = aoe ? aoe->GetaVertex() : nullptr;
    WVertex *vb = aoe ? aoe->GetbVertex() : nullptr;
    WFace *fa = aoe ? aoe->GetaFace() : nullptr;
    WFace *fb = aoe ? aoe->GetbFace() : nullptr;
    Freestyle::Log::write("wxedge", "edge_added",
        [&](Freestyle::Log::JsonWriter &w) {
          w.key_uint("shape_id", shape_id);
          w.key_int("edge_id", e->GetId());
          w.key_int("va_id", va ? va->GetId() : -1);
          w.key_int("vb_id", vb ? vb->GetId() : -1);
          w.key_int("face_a_id", fa ? fa->GetId() : -1);
          w.key_int("face_b_id", fb ? fb->GetId() : -1);
          w.key_bool("is_border", fa == nullptr || fb == nullptr);
        });
  }

  /* Face exemplars. */
  const size_t f_exemplar_count = std::min(kFs3Exemplars, faces.size());
  for (size_t i = 0; i < f_exemplar_count; ++i) {
    WFace *f = faces[i];
    const std::vector<WOEdge *> &face_edges = f->getEdgeList();
    Geometry::Vec3f &fn = f->GetNormal();
    const float nrm[3] = {fn[0], fn[1], fn[2]};
    Freestyle::Log::write("wxedge", "face_added",
        [&](Freestyle::Log::JsonWriter &w) {
          w.key_uint("shape_id", shape_id);
          w.key_int("face_id", f->GetId());
          w.key_uint("num_oedges", static_cast<uint64_t>(face_edges.size()));
          w.key_int("material_idx", static_cast<int>(f->frs_materialIndex()));
          w.key_float_array("face_normal", nrm, 3);
          /* Vertex IDs around the face. */
          w.begin_array("vertex_ids");
          for (WOEdge *oe : face_edges) {
            WVertex *v = oe ? oe->GetaVertex() : nullptr;
            w.elem_int(v ? v->GetId() : -1);
          }
          w.end_array();
        });
  }

  /* Tier 1 summary. */
  Freestyle::Log::write("wxedge", "shape_summary",
      [&](Freestyle::Log::JsonWriter &w) {
        w.key_uint("shape_id", shape_id);
        w.key_int("ob_id", shape.GetId());
        w.key_uint("num_vertices", static_cast<uint64_t>(vertices.size()));
        w.key_uint("num_edges", static_cast<uint64_t>(edges.size()));
        w.key_uint("num_faces", static_cast<uint64_t>(faces.size()));
        w.key_uint("num_border_edges", num_border);
        w.key_uint("num_paired_edges", num_paired);
      });
}

}  // namespace
#endif /* FREESTYLE_LOG_ENABLE */

void WXEdgeBuilder::visitIndexedFaceSet(IndexedFaceSet &ifs)
{
  if (_pRenderMonitor && _pRenderMonitor->testBreak()) {
    return;
  }
  WXShape *shape = new WXShape;
  if (!buildWShape(*shape, ifs)) {
    delete shape;
    return;
  }
  shape->setId(ifs.getId().getFirst());
  shape->setName(ifs.getName());
  shape->setLibraryPath(ifs.getLibraryPath());
  // ifs.setId(shape->GetId());

#ifdef FREESTYLE_LOG_ENABLE
  if (Freestyle::Log::enabled()) {
    const uint32_t shape_id = Freestyle::Log::newId("shape_wxedge");
    fs_log_stage3(*shape, shape_id);
  }
#endif
}

void WXEdgeBuilder::buildWVertices(WShape &shape, const float *vertices, uint vsize)
{
  WXVertex *vertex;
  for (uint i = 0; i < vsize; i += 3) {
    vertex = new WXVertex(Vec3f(vertices[i], vertices[i + 1], vertices[i + 2]));
    vertex->setId(i / 3);
    shape.AddVertex(vertex);
  }
}

} /* namespace Freestyle */
