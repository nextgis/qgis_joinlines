from pathlib import Path
from typing import Optional

from qgis.core import (
    Qgis,
    QgsApplication,
    QgsDistanceArea,
    QgsFeatureRequest,
    QgsGeometry,
    QgsVectorLayer,
)
from qgis.PyQt.QtCore import QCoreApplication, QTranslator
from qgis.PyQt.QtGui import QIcon
from qgis.PyQt.QtWidgets import QAction, QMenu, QMessageBox

from joinlines.about_dialog import AboutDialog


class joinlines:
    def __init__(self, iface):
        """Initialize the class"""
        self.iface = iface
        self._translator = None

    def initGui(self):
        self.__init_translator()
        icons_dir = Path(__file__).parent / "icons"
        icon = QIcon(str(icons_dir / "joinlines_logo.svg"))
        vector_menu = self.iface.vectorMenu()
        self.menu = QMenu(self.tr("&Join lines"), vector_menu)
        self.menu.setIcon(icon)
        self.action = QAction(
            icon,
            self.tr("Join two lines"),
            self.menu,
        )
        self.action.setWhatsThis(self.tr("Permanently join two lines"))
        self.action.setStatusTip(
            self.tr(
                "Permanently join two lines (removes lines used for joining)"
            )
        )

        self.action.triggered.connect(self.run)

        self.about_action = QAction(
            QgsApplication.getThemeIcon("mActionPropertiesWidget.svg"),
            self.tr("About"),
            self.menu,
        )

        self.about_action.triggered.connect(self.about)

        self.menu.addAction(self.action)
        self.menu.addAction(self.about_action)
        vector_menu.addMenu(self.menu)
        self.iface.addVectorToolBarIcon(self.action)

        self.help_action = QAction(
            icon,
            "Join lines",
            self.iface.mainWindow(),
        )
        self.help_action.triggered.connect(self.about)
        plugin_help_menu = self.iface.pluginHelpMenu()
        assert plugin_help_menu is not None
        plugin_help_menu.addAction(self.help_action)

    def unload(self):
        self.iface.removeVectorToolBarIcon(self.action)
        self.iface.vectorMenu().removeAction(self.menu.menuAction())
        self.menu.deleteLater()
        self.menu = None
        self.action = None
        self.about_action = None

        self.iface.pluginHelpMenu().removeAction(self.help_action)
        self.help_action.deleteLater()
        self.help_action = None
        if self._translator is not None:
            QCoreApplication.removeTranslator(self._translator)
            self._translator = None

    def about(self):
        dlg = AboutDialog(__package__, self.iface.mainWindow())
        dlg.exec()
        dlg.deleteLater()

    def __init_translator(self):
        locale = QgsApplication.instance().locale()
        translator = QTranslator()
        directory = Path(__file__).parent / "i18n"
        if translator.load(f"joinlines_{locale}", str(directory)):
            QCoreApplication.installTranslator(translator)
            self._translator = translator

    def run(self):
        cl = self.iface.activeLayer()
        # cl = self.iface.mapCanvas().currentLayer()
        if cl is None:
            infoString = self.tr("No layers selected")
            QMessageBox.information(
                self.iface.mainWindow(), self.tr("Warning"), infoString
            )
            return
        if not isinstance(cl, QgsVectorLayer):
            infoString = self.tr("Not a vector layer")
            QMessageBox.information(
                self.iface.mainWindow(), self.tr("Warning"), infoString
            )
            return
        if cl.geometryType() != Qgis.GeometryType.Line:
            infoString = self.tr("Not a line layer")
            QMessageBox.information(
                self.iface.mainWindow(), self.tr("Warning"), infoString
            )
            return
        featids = cl.selectedFeatureIds()
        if len(featids) != 2:
            infoString = self.tr("Only two lines should be selected")
            QMessageBox.information(
                self.iface.mainWindow(), self.tr("Warning"), infoString
            )
            return
        selfeats = cl.selectedFeatures()
        geom0 = QgsGeometry(selfeats[0].geometry())
        geom1 = QgsGeometry(selfeats[1].geometry())

        # Find intersection point (not used!)
        # itspnt = QgsPoint(itsct.vertexAt(0))
        # if QgsPoint(itsct.vertexAt(1))!=QgsPoint(0,0):
        #   infoString = "Intersection contains more then 1 point"
        #   QMessageBox.information(self.iface.mainWindow(),"Warning",infoString)
        #   return
        itsct = geom1.intersection(geom0)
        itspnt = itsct.vertexAt(0)
        if not itsct.vertexAt(1).isEmpty():
            infoString = self.tr("Intersection contains more then 1 point")
            QMessageBox.information(
                self.iface.mainWindow(), self.tr("Warning"), infoString
            )
            return

        # get first and last point for each line
        geom0.convertToSingleType()
        geom1.convertToSingleType()
        lastpointindex0 = len(geom0.asPolyline()) - 1
        lastpointindex1 = len(geom1.asPolyline()) - 1
        # lastpointindex0 = len(geom0.asMultiPolyline) - 1
        # lastpointindex1 = len(geom1.asMultiPolyline) - 1
        pnt00 = geom0.vertexAt(0)
        pnt01 = geom0.vertexAt(lastpointindex0)
        pnt10 = geom1.vertexAt(0)
        pnt11 = geom1.vertexAt(lastpointindex1)

        if itspnt != pnt00 and itspnt != pnt01:
            # create two lists of points
            pnts0 = geom0.asPolyline()
            pnts1 = geom1.asPolyline()

            # split first line
            res, newlist, _ = geom1.splitGeometry(pnts0, False)
            if res != Qgis.GeometryOperationResult.Success:
                QMessageBox.warning(
                    self.iface.mainWindow(),
                    self.tr("Join error"),
                    self.tr("Lines should have common point or intersection"),
                )
                return
            pnts = geom1.asPolyline()
            f = QgsDistanceArea()
            dist1 = f.measureLine(pnts)

            pnts = newlist[0].asPolyline()
            f = QgsDistanceArea()
            dist2 = f.measureLine(pnts)

            if dist1 > dist2:
                cl.changeGeometry(featids[0], geom1)

            if dist2 > dist1:
                cl.changeGeometry(featids[0], newlist[0])

            # split second line

            res, newlist, _ = geom0.splitGeometry(pnts1, False)
            if res != Qgis.GeometryOperationResult.Success:
                QMessageBox.warning(
                    self.iface.mainWindow(),
                    self.tr("Join error"),
                    self.tr("Lines should have common point or intersection"),
                )
                return
            pnts = geom0.asPolyline()
            f = QgsDistanceArea()
            dist1 = f.measureLine(pnts)

            pnts = newlist[0].asPolyline()
            f = QgsDistanceArea()
            dist2 = f.measureLine(pnts)

            if dist1 > dist2:
                cl.changeGeometry(featids[1], geom0)

            if dist2 > dist1:
                cl.changeGeometry(featids[1], newlist[0])

            # Get new geometries back

            request = QgsFeatureRequest().setFilterFids(featids)
            features = [feat for feat in cl.getFeatures(request)]

            f0 = features[0]
            geom0 = QgsGeometry(f0.geometry())

            f1 = features[1]
            geom1 = QgsGeometry(f1.geometry())

            # get first and last point for each line
            lastpointindex0 = len(geom0.asPolyline()) - 1
            lastpointindex1 = len(geom1.asPolyline()) - 1
            pnt00 = geom0.vertexAt(0)
            pnt01 = geom0.vertexAt(lastpointindex0)
            pnt10 = geom1.vertexAt(0)
            pnt11 = geom1.vertexAt(lastpointindex1)

        # combine two lines based on 4 possible cases
        respnts = []
        if pnt00 == pnt10:
            pnts1res = geom0.asPolyline()
            pnts1res.reverse()
            respnts = geom1.asPolyline()
            del respnts[0]
            pnts1res.extend(respnts)
            respnts = pnts1res

        if pnt00 == pnt11:
            pnts1res = geom0.asPolyline()
            respnts = geom1.asPolyline()
            del pnts1res[0]
            respnts.extend(pnts1res)

        if pnt01 == pnt10:
            pnts1res = geom0.asPolyline()
            respnts = geom1.asPolyline()
            del respnts[0]
            pnts1res.extend(respnts)
            respnts = pnts1res

        if pnt01 == pnt11:
            pnts1res = geom0.asPolyline()
            respnts = geom1.asPolyline()
            respnts.reverse()
            del respnts[0]
            pnts1res.extend(respnts)
            respnts = pnts1res

        newgeom = QgsGeometry.fromPolylineXY(respnts)

        # selfeats[0].setGeometry(newgeom)
        # curLayer.commitChanges()
        cl.startEditing()
        cl.beginEditCommand(self.tr("Join selected lines"))
        cl.changeGeometry(featids[0], newgeom)
        cl.endEditCommand()
        cl.beginEditCommand(self.tr("Delete feature"))
        cl.deleteFeature(featids[1])
        cl.endEditCommand()
        self.iface.mapCanvas().refresh()

    def tr(
        self,
        source_text: str,
        disambiguation: Optional[str] = None,
        n: int = -1,
    ) -> str:
        return QgsApplication.translate(
            "joinlines", source_text, disambiguation, n
        )
