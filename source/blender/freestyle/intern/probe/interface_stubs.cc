#include "../view_map/Interface0D.h"
#include "../view_map/Interface1D.h"

namespace Freestyle {

real Interface0D::getX() const
{
  return 0;
}

real Interface0D::getY() const
{
  return 0;
}

real Interface0D::getZ() const
{
  return 0;
}

Geometry::Vec3r Interface0D::getPoint3D() const
{
  return 0;
}

real Interface0D::getProjectedX() const
{
  return 0;
}

real Interface0D::getProjectedY() const
{
  return 0;
}

real Interface0D::getProjectedZ() const
{
  return 0;
}

Geometry::Vec2r Interface0D::getPoint2D() const
{
  return 0;
}

FEdge *Interface0D::getFEdge(Interface0D & /*element*/)
{
  return nullptr;
}

Id Interface0D::getId() const
{
  return 0;
}

Nature::VertexNature Interface0D::getNature() const
{
  return Nature::POINT;
}

SVertex *Interface0D::castToSVertex()
{
  return nullptr;
}

ViewVertex *Interface0D::castToViewVertex()
{
  return nullptr;
}

NonTVertex *Interface0D::castToNonTVertex()
{
  return nullptr;
}

TVertex *Interface0D::castToTVertex()
{
  return nullptr;
}

Interface0DIterator Interface1D::verticesBegin()
{
  return Interface0DIterator();
}

Interface0DIterator Interface1D::verticesEnd()
{
  return Interface0DIterator();
}

Interface0DIterator Interface1D::pointsBegin(float /*t*/)
{
  return Interface0DIterator();
}

Interface0DIterator Interface1D::pointsEnd(float /*t*/)
{
  return Interface0DIterator();
}

real Interface1D::getLength2D() const
{
  return 0;
}

Id Interface1D::getId() const
{
  return Id(0, 0);
}

Nature::EdgeNature Interface1D::getNature() const
{
  return Nature::NO_FEATURE;
}

}  // namespace Freestyle
