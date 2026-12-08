"""
Interactive World Map widget for GeoMaster (PySide6 QGraphicsView).
Decodes world-atlas TopoJSON (data/world-110m.json) in pure Python, renders
country polygons + microstate markers, supports smooth zoom/pan, hover,
click selection, hint fly-to, and light/dark themes.
"""

from __future__ import annotations

import json
import os
from typing import Dict, List, Optional, Tuple

from PySide6.QtCore import QEvent, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import (
    QBrush,
    QColor,
    QLinearGradient,
    QNativeGestureEvent,
    QPainter,
    QPainterPath,
    QPen,
    QWheelEvent,
)
from PySide6.QtWidgets import (
    QGraphicsEllipseItem,
    QGraphicsItem,
    QGraphicsPathItem,
    QGraphicsScene,
    QGraphicsView,
    QHBoxLayout,
    QPushButton,
    QWidget,
)

from theme import DARK_PALETTE, LIGHT_PALETTE

MAP_W = 1000.0
MAP_H = 500.0


def project(lon: float, lat: float) -> Tuple[float, float]:
    """Equirectangular projection mapping lon[-180..180], lat[90..-90] to scene coords."""
    x = (lon + 180.0) / 360.0 * MAP_W
    y = (90.0 - lat) / 180.0 * MAP_H
    return x, y


def decode_topojson(topo_path: str) -> List[Tuple[str, List[List[Tuple[float, float]]]]]:
    """
    Pure-Python TopoJSON decoder for world-atlas countries-110m.json.
    Returns list of (iso_num_str, list_of_rings) where each ring is [(lon, lat), ...].
    """
    with open(topo_path, "r", encoding="utf-8") as f:
        topo = json.load(f)

    transform = topo.get("transform", {})
    scale = transform.get("scale", [1.0, 1.0])
    translate = transform.get("translate", [0.0, 0.0])

    decoded_arcs: List[List[Tuple[float, float]]] = []
    for arc in topo.get("arcs", []):
        pts: List[Tuple[float, float]] = []
        x = 0.0
        y = 0.0
        for dx, dy in arc:
            x += dx
            y += dy
            pts.append((x * scale[0] + translate[0], y * scale[1] + translate[1]))
        decoded_arcs.append(pts)

    def stitch_ring(arc_indices: List[int]) -> List[Tuple[float, float]]:
        ring: List[Tuple[float, float]] = []
        for idx in arc_indices:
            if idx < 0:
                pts = list(reversed(decoded_arcs[~idx]))
            else:
                pts = decoded_arcs[idx]
            if ring and pts and ring[-1] == pts[0]:
                ring.extend(pts[1:])
            else:
                ring.extend(pts)
        return ring

    geoms = topo.get("objects", {}).get("countries", {}).get("geometries", [])
    result: List[Tuple[str, List[List[Tuple[float, float]]]]] = []
    for g in geoms:
        iso_num = str(g.get("id", "")).zfill(3)
        gtype = g.get("type")
        rings: List[List[Tuple[float, float]]] = []
        if gtype == "Polygon":
            for arc_ring in g.get("arcs", []):
                rings.append(stitch_ring(arc_ring))
        elif gtype == "MultiPolygon":
            for poly in g.get("arcs", []):
                for arc_ring in poly:
                    rings.append(stitch_ring(arc_ring))
        if rings:
            result.append((iso_num, rings))
    return result


class CountryPathItem(QGraphicsPathItem):
    def __init__(self, code: str, name: str, path: QPainterPath, on_click) -> None:
        super().__init__(path)
        self.code = code
        self.name = name
        self._on_click = on_click
        self.state = "default"
        self._hovered = False
        self.setAcceptHoverEvents(True)
        self.setCursor(Qt.PointingHandCursor)

    def hoverEnterEvent(self, event) -> None:
        self._hovered = True
        self.setZValue(5)
        self.update_style()
        super().hoverEnterEvent(event)

    def hoverLeaveEvent(self, event) -> None:
        self._hovered = False
        self.setZValue(1 if self.state == "default" else 3)
        self.update_style()
        super().hoverLeaveEvent(event)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton and self._on_click:
            self._on_click(self.code)
        super().mousePressEvent(event)

    def set_palette(self, palette: Dict[str, str]) -> None:
        self._palette = palette
        self.update_style()

    def set_state(self, state: str) -> None:
        self.state = state
        self.setZValue(3 if state != "default" else 1)
        self.update_style()

    def update_style(self) -> None:
        p = getattr(self, "_palette", DARK_PALETTE)
        if self.state == "correct":
            fill = QColor(p["land_correct"])
        elif self.state == "wrong":
            fill = QColor(p["land_wrong"])
        elif self.state == "hint":
            fill = QColor(p["land_hint"])
        elif self._hovered:
            fill = QColor(p["land_hover"])
        else:
            fill = QColor(p["land"])

        border = QColor(p["land_border"])
        pen = QPen(border, 0.7)
        pen.setCosmetic(True)
        self.setPen(pen)
        self.setBrush(QBrush(fill))


class MicrostateMarker(QGraphicsEllipseItem):
    def __init__(self, code: str, name: str, x: float, y: float, on_click) -> None:
        r = 3.2
        super().__init__(x - r, y - r, r * 2, r * 2)
        self.code = code
        self.name = name
        self._on_click = on_click
        self.state = "default"
        self._hovered = False
        self.setZValue(10)
        self.setAcceptHoverEvents(True)
        self.setCursor(Qt.PointingHandCursor)

    def hoverEnterEvent(self, event) -> None:
        self._hovered = True
        self.update_style()
        super().hoverEnterEvent(event)

    def hoverLeaveEvent(self, event) -> None:
        self._hovered = False
        self.update_style()
        super().hoverLeaveEvent(event)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton and self._on_click:
            self._on_click(self.code)
        super().mousePressEvent(event)

    def set_palette(self, palette: Dict[str, str]) -> None:
        self._palette = palette
        self.update_style()

    def set_state(self, state: str) -> None:
        self.state = state
        self.update_style()

    def update_style(self) -> None:
        p = getattr(self, "_palette", DARK_PALETTE)
        if self.state == "correct":
            fill = QColor(p["land_correct"])
        elif self.state == "wrong":
            fill = QColor(p["land_wrong"])
        elif self.state == "hint":
            fill = QColor(p["land_hint"])
        elif self._hovered:
            fill = QColor(p["primary"])
        else:
            fill = QColor(p["primary_soft"])

        pen = QPen(QColor(p["primary"]), 1.1)
        pen.setCosmetic(True)
        self.setPen(pen)
        self.setBrush(QBrush(fill))


class WorldMapView(QGraphicsView):
    def __init__(self, scene: QGraphicsScene, parent: Optional[QWidget] = None) -> None:
        super().__init__(scene, parent)
        self.setRenderHint(QPainter.Antialiasing, True)
        self.setDragMode(QGraphicsView.ScrollHandDrag)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.AnchorViewCenter)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setFrameShape(QGraphicsView.NoFrame)
        self._zoom_level = 1.0

    def viewportEvent(self, event: QEvent) -> bool:
        if event.type() == QEvent.NativeGesture:
            ng = event
            if isinstance(ng, QNativeGestureEvent) and ng.gestureType() == Qt.ZoomNativeGesture:
                factor = 1.0 + ng.value()
                if factor > 0.1:
                    self.zoom_by(factor)
                return True
        return super().viewportEvent(event)

    def wheelEvent(self, event: QWheelEvent) -> None:
        # macOS trackpad two-finger scroll emits pixelDelta -> pan smoothly
        pd = event.pixelDelta()
        if not pd.isNull():
            hbar = self.horizontalScrollBar()
            vbar = self.verticalScrollBar()
            hbar.setValue(hbar.value() - pd.x())
            vbar.setValue(vbar.value() - pd.y())
            event.accept()
            return
        # Standard mouse wheel -> zoom
        dy = event.angleDelta().y()
        if dy != 0:
            factor = 1.18 if dy > 0 else 1 / 1.18
            self.zoom_by(factor)
            event.accept()

    def zoom_by(self, factor: float) -> None:
        new_zoom = self._zoom_level * factor
        if 0.8 <= new_zoom <= 14.0:
            self._zoom_level = new_zoom
            self.scale(factor, factor)

    def reset_view(self) -> None:
        self._zoom_level = 1.0
        self.resetTransform()
        self.fitInView(QRectF(0, 25, MAP_W, MAP_H - 60), Qt.KeepAspectRatio)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if self._zoom_level == 1.0:
            self.fitInView(QRectF(0, 25, MAP_W, MAP_H - 60), Qt.KeepAspectRatio)


class WorldMapWidget(QWidget):
    countryClicked = Signal(str)

    def __init__(self, topo_path: str, countries: List[Dict], parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.topo_path = topo_path
        self.countries = countries
        self._dark = True
        self._items_by_code: Dict[str, List[QGraphicsItem]] = {}
        self._country_by_code: Dict[str, Dict] = {c["code"]: c for c in countries}

        self.scene = QGraphicsScene(0, 0, MAP_W, MAP_H, self)
        self.view = WorldMapView(self.scene, self)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.view)

        # Floating zoom controls
        self._ctrl_bar = QWidget(self)
        ctrl_lay = QHBoxLayout(self._ctrl_bar)
        ctrl_lay.setContentsMargins(6, 6, 6, 6)
        ctrl_lay.setSpacing(6)
        for label, cb in [("+", lambda: self.view.zoom_by(1.35)), ("−", lambda: self.view.zoom_by(1 / 1.35)), ("Сброс", self.view.reset_view)]:
            btn = QPushButton(label)
            btn.setFixedHeight(30)
            btn.clicked.connect(cb)
            ctrl_lay.addWidget(btn)
        self._ctrl_bar.adjustSize()

        self._build_map()
        self.apply_theme(True)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._ctrl_bar.move(self.width() - self._ctrl_bar.width() - 14, self.height() - self._ctrl_bar.height() - 14)

    def _build_map(self) -> None:
        num_to_country = {str(c.get("num", "")).zfill(3): c for c in self.countries if c.get("num")}
        rendered_codes = set()

        if os.path.isfile(self.topo_path):
            features = decode_topojson(self.topo_path)
            for iso_num, rings in features:
                c = num_to_country.get(iso_num)
                code = c["code"] if c else f"_unmapped_{iso_num}"
                name = c["name"] if c else ""
                path = QPainterPath()
                for ring in rings:
                    if len(ring) < 2:
                        continue
                    prev_lon = ring[0][0]
                    x0, y0 = project(ring[0][0], ring[0][1])
                    path.moveTo(x0, y0)
                    for lon, lat in ring[1:]:
                        x, y = project(lon, lat)
                        if abs(lon - prev_lon) > 180.0:
                            path.moveTo(x, y)
                        else:
                            path.lineTo(x, y)
                        prev_lon = lon
                item = CountryPathItem(code, name, path, self._handle_click if c else None)
                self.scene.addItem(item)
                self._items_by_code.setdefault(code, []).append(item)
                if c:
                    rendered_codes.add(code)

        # Add clickable markers for microstates or countries missing from 110m polygons
        for c in self.countries:
            code = c["code"]
            if c.get("small") or code not in rendered_codes:
                lon = float(c.get("lon", 0.0))
                lat = float(c.get("lat", 0.0))
                x, y = project(lon, lat)
                marker = MicrostateMarker(code, c["name"], x, y, self._handle_click)
                self.scene.addItem(marker)
                self._items_by_code.setdefault(code, []).append(marker)

    def _handle_click(self, code: str) -> None:
        if not code.startswith("_unmapped_"):
            self.countryClicked.emit(code)

    def apply_theme(self, dark: bool) -> None:
        self._dark = dark
        p = DARK_PALETTE if dark else LIGHT_PALETTE
        grad = QLinearGradient(0, 0, 0, MAP_H)
        grad.setColorAt(0.0, QColor(p["ocean_top"]))
        grad.setColorAt(1.0, QColor(p["ocean_bottom"]))
        self.scene.setBackgroundBrush(QBrush(grad))
        for items in self._items_by_code.values():
            for it in items:
                it.set_palette(p)

    def clear_states(self) -> None:
        for items in self._items_by_code.values():
            for it in items:
                it.set_state("default")

    def set_country_state(self, code: str, state: str) -> None:
        for it in self._items_by_code.get(code, []):
            it.set_state(state)

    def fly_to_country(self, code: str) -> None:
        c = self._country_by_code.get(code)
        if not c:
            return
        x, y = project(float(c.get("lon", 0.0)), float(c.get("lat", 0.0)))
        self.view.resetTransform()
        self.view._zoom_level = 3.2
        self.view.scale(3.2, 3.2)
        self.view.centerOn(QPointF(x, y))
