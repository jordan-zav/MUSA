"""Qt and QGIS API names used across the supported runtime versions."""

from qgis.PyQt.QtCore import QT_VERSION
from qgis.core import Qgis, QgsMapLayerProxyModel, QgsProcessing, QgsProcessingParameterNumber, QgsWkbTypes

if QT_VERSION >= 0x060000:
    from qgis.PyQt.QtGui import QAction as QAction
else:
    from qgis.PyQt.QtWidgets import QAction as QAction


if hasattr(Qgis, "GeometryType"):
    LINE_GEOMETRY = Qgis.GeometryType.Line
    POLYGON_GEOMETRY = Qgis.GeometryType.Polygon
else:
    LINE_GEOMETRY = QgsWkbTypes.LineGeometry
    POLYGON_GEOMETRY = QgsWkbTypes.PolygonGeometry

if hasattr(Qgis, "LayerFilter"):
    LINE_LAYER = Qgis.LayerFilter.LineLayer
    POLYGON_LAYER = Qgis.LayerFilter.PolygonLayer
else:
    LINE_LAYER = QgsMapLayerProxyModel.LineLayer
    POLYGON_LAYER = QgsMapLayerProxyModel.PolygonLayer

SOURCE_TYPE = getattr(Qgis, "ProcessingSourceType", QgsProcessing)
NUMBER_TYPE = getattr(Qgis, "ProcessingNumberParameterType", QgsProcessingParameterNumber)


def mouse_position(event):
    """Return widget coordinates as a QPoint with either Qt binding."""
    return event.position().toPoint() if QT_VERSION >= 0x060000 else event.pos()


def enum_int(member):
    """Adapt scoped Qt enums for APIs whose parameters are still plain int."""
    return int(getattr(member, "value", member))
