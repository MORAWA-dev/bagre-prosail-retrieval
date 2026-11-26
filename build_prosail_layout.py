"""Create a portable QGIS project and A3 map from the real scene retrieval."""
import os, sys, shutil
from pathlib import Path
mac=Path("/Applications/QGIS.app/Contents/Resources/qgis")
if mac.is_dir():
    os.environ.setdefault("PROJ_DATA",str(mac/"proj"))
    os.environ.setdefault("PROJ_LIB",str(mac/"proj"))
from qgis.core import *
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtGui import QColor,QFont
source,out=map(lambda x:Path(x).resolve(),sys.argv[1:3])
out.mkdir(parents=True,exist_ok=True); rasters=out/"rasters";rasters.mkdir(exist_ok=True)
app=QgsApplication([],False)
if mac.is_dir(): app.setPrefixPath(str(mac),True)
app.initQgis()
project=QgsProject.instance();crs=QgsCoordinateReferenceSystem("EPSG:32630");project.setCrs(crs)
INK="#173c42"
pal=["#e8f4e1","#a8d396","#63ac7b","#25837b","#165b76","#183b5f"]
cabpal=["#f4e6ad","#dfbd66","#a09f43","#57934a","#287544","#16422c"]
fapparpal=["#f3e8c8","#bae0bd","#72c1ae","#43979d","#286481","#153e6b"]
def getlayer(name,title):
    dst=rasters/name
    shutil.copy2(source/name,dst)
    l=QgsRasterLayer(str(dst),title)
    assert l.isValid() and l.crs().authid()=="EPSG:32630",name
    project.addMapLayer(l);return l
def continuous(name,title,lo,hi,colors):
    l=getlayer(name,title)
    shader=QgsColorRampShader(lo,hi);shader.setColorRampType(QgsColorRampShader.Interpolated)
    shader.setColorRampItemList([QgsColorRampShader.ColorRampItem(lo+(hi-lo)*i/(len(colors)-1),QColor(c),"") for i,c in enumerate(colors)])
    rs=QgsRasterShader(lo,hi);rs.setRasterShaderFunction(shader)
    r=QgsSingleBandPseudoColorRenderer(l.dataProvider(),1,rs);r.setClassificationMin(lo);r.setClassificationMax(hi)
    l.setRenderer(r);return l
lai=continuous("lai.tif","Retrieved LAI (m²/m²)",0,4,pal)
cab=continuous("cab.tif","Retrieved leaf chlorophyll (µg/cm²)",0,80,cabpal)
fapar=continuous("fapar_direct.tif","Modeled direct-beam fAPAR",0,1,fapparpal)
support=getlayer("spectral_support.tif","Spectral support")
support.setRenderer(QgsPalettedRasterRenderer(support.dataProvider(),1,[
    QgsPalettedRasterRenderer.Class(0,QColor("#ce654b"),"Outside spectral support"),
    QgsPalettedRasterRenderer.Class(1,QColor("#337f73"),"Within spectral support")]))
for l in (cab,fapar,support):
    assert l.extent()==lai.extent() and l.width()==lai.width() and l.height()==lai.height()
    project.layerTreeRoot().findLayer(l.id()).setItemVisibilityChecked(False)
project.viewSettings().setDefaultViewExtent(QgsReferencedRectangle(lai.extent(),crs))
layout=QgsPrintLayout(project);layout.initializeDefaults();layout.setName("Bagré PROSAIL | 16 April 2021")
layout.pageCollection().pages()[0].setPageSize("A3",QgsLayoutItemPage.Landscape)
layout.renderContext().setDpi(240)
def place(it,x,y,w,h):
    layout.addLayoutItem(it);it.attemptMove(QgsLayoutPoint(x,y));it.attemptResize(QgsLayoutSize(w,h));return it
def label(s,x,y,w,h,size=10,bold=False):
    it=QgsLayoutItemLabel(layout);it.setText(s);it.setMargin(0);f=QFont("Helvetica Neue")
    f.setPointSizeF(size);f.setBold(bold);it.setFont(f);it.setFontColor(QColor(INK));it.setVAlign(Qt.AlignVCenter)
    return place(it,x,y,w,h)
def box(x,y,w,h,c):
    it=QgsLayoutItemShape(layout);it.setShapeType(QgsLayoutItemShape.Rectangle)
    it.setSymbol(QgsFillSymbol.createSimple({"color":c,"outline_style":"no"}))
    return place(it,x,y,w,h)
def drawmap(l,x,y,title):
    label(title,x,y-8,126,6,13,True)
    it=QgsLayoutItemMap(layout);place(it,x,y,116,108)
    it.setCrs(crs);it.setLayers([l]);it.setKeepLayerSet(True);it.storeCurrentLayerStyles();it.setKeepLayerStyles(True)
    it.zoomToExtent(lai.extent());it.setFrameEnabled(True);it.setFrameStrokeColor(QColor("#9ca8ab"))
    return it
def ramp(x,y,colors,lo,hi,unit):
    for i in range(80):
        t=(i+.5)/80*(len(colors)-1);j=min(int(t),len(colors)-2);f=t-j
        a,b=QColor(colors[j]),QColor(colors[j+1])
        c=QColor(*[round(u+(v-u)*f) for u,v in zip(a.getRgb()[:3],b.getRgb()[:3])])
        box(x+i*1.2,y,1.21,4,c.name())
    label(str(lo),x,y+4,25,5,9);label(str(hi)+" "+unit,x+75,y+4,55,5,9)
label("Physics-informed vegetation retrieval in Bagré, Burkina Faso",14,5,392,12,23,True)
label("Sentinel-2 | 16 April 2021 | PROSPECT-D + FourSAIL inversion | 20 m output grid",14,17,392,8,13)
m=drawmap(lai,14,37,"A. Leaf area index (LAI)")
drawmap(cab,145,37,"B. Leaf chlorophyll (Cab)")
drawmap(fapar,14,166,"C. Direct-beam fAPAR approximation")
drawmap(support,145,166,"D. Spectral support")
label("Map legends",280,32,126,8,15,True)
label("A | LAI",280,42,126,6,11,True);ramp(280,49,pal,0,4,"m²/m²")
label("B | Cab",280,62,126,6,11,True);ramp(280,69,cabpal,0,80,"µg/cm²")
label("C | Fraction of absorbed PAR",280,82,126,6,11,True);ramp(280,89,fapparpal,0,1,"")
box(280,103,5,4,"#337f73");label("Within support",287,102,60,6,10)
box(280,111,5,4,"#ce654b");label("Outside support",287,110,65,6,10)
label("White: not eligible or masked.",280,119,126,6,10)
box(280,128,126,.3,"#a0aaaa")
label("Retrieval and transferability",280,132,126,8,15,True)
label("15,550 of 17,480 eligible pixels (88.96%)",280,142,126,6,11,True)
label("Mean LAI 1.42 | Cab 38.14 | fAPAR 0.495",280,151,126,6,10)
label("Synthetic LAI R²: 0.730 → 0.165 under shift",280,160,126,6,10)
label("fAPAR interval coverage: 89.1% → 42.3%",280,169,126,6,10)
label("MODIS LAI (500 m, 20 paired cells):",280,178,126,6,10,True)
label("RMSE 0.403 m²/m² | r = 0.165",280,186,126,6,10)
label("Product agreement is not field validation.",280,196,126,6,10)
label("Spectral support is not validated accuracy.",280,204,126,6,10)
label("↑ N (grid north)",280,231,126,7,12,True)
scale=QgsLayoutItemScaleBar(layout);scale.setStyle("Single Box");scale.setLinkedMap(m);scale.applyDefaultSize()
scale.setUnits(Qgis.DistanceUnit.Kilometers);scale.setUnitsPerSegment(1);scale.setNumberOfSegments(2);scale.setNumberOfSegmentsLeft(0)
scale.setUnitLabel("km");scale.setHeight(2);scale.setFont(QFont("Helvetica Neue",10));layout.addLayoutItem(scale);scale.attemptMove(QgsLayoutPoint(280,243))
layout.setReferenceMap(m);box(14,280,392,.3,"#a0aaaa")
label("Sources: Sentinel-2 L2A, ESA WorldCover 2021; PROSAIL synthetic LUT; MODIS MOD15A2H. WGS 84 / UTM 30N.",14,282,392,6,9)
label("Ibrahim Kabore | November 2026 | Exploratory biophysical retrieval; fAPAR is direct-beam approximation; no independent field validation.",14,289,392,6,9)
project.layoutManager().addLayout(layout);project.setFilePathStorage(Qgis.FilePathType.Relative)
project.setFileName(str(out/"Bagre_PROSAIL_2021.qgz"));assert project.write()
export=QgsLayoutExporter(layout);img=QgsLayoutExporter.ImageExportSettings();img.dpi=240
pdf=QgsLayoutExporter.PdfExportSettings();pdf.dpi=240
assert export.exportToImage(str(out/"Bagre_PROSAIL_2021.png"),img)==QgsLayoutExporter.Success
assert export.exportToPdf(str(out/"Bagre_PROSAIL_2021.pdf"),pdf)==QgsLayoutExporter.Success
print("QGIS project, PDF and PNG exported")
