import numpy as np, sys
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import pathlib; D=pathlib.Path(__file__).parent; SRC=D/'_modele_original.png'
orig=np.array(Image.open(SRC).convert('RGB')).astype(int)
clean=np.array(Image.open(D/'_modele_vide.png').convert('RGB')).astype(int)
H,W=clean.shape[:2]
# fond transparent
bg=np.array([252,254,251]); d=np.abs(clean-bg).sum(axis=2)
alpha=np.clip((d-6)*255/30,0,255).astype(np.uint8)
base=Image.fromarray(np.dstack([clean.astype(np.uint8),alpha]),'RGBA')
# petits rayons (copiés de l'original), relatifs au coin bas-droit du mot (734,220)
X0,Y0,X1,Y1=650,140,792,270
sub=orig[Y0:Y1,X0:X1]; wa=np.clip((sub.min(axis=2)-200)*255/55,0,255)
yy,xx=np.mgrid[Y0:Y1,X0:X1]; wa[(xx<737)&(yy<224)]=0
rays=Image.fromarray(np.dstack([np.full(sub.shape,255,np.uint8),wa.astype(np.uint8)]),'RGBA')
RX,RY=734-X0,222-Y0
FB='/root/.fonts/Ubuntu-Bold.ttf' ; FM='/root/.fonts/Ubuntu-Medium.ttf'
import os
FB=os.path.expanduser('~/.fonts/Ubuntu-Bold.ttf'); FM=os.path.expanduser('~/.fonts/Ubuntu-Medium.ttf')
def shadowed(txt,font,angle=0,shadow=(40,40,70,140)):
    l,t,r,b=font.getbbox(txt); w,h=r-l+20,b-t+20
    lay=Image.new('RGBA',(w,h),(0,0,0,0)); sh=Image.new('RGBA',(w,h),(0,0,0,0))
    ImageDraw.Draw(sh).text((10-l+2,10-t+3),txt,font=font,fill=shadow)
    sh=sh.filter(ImageFilter.GaussianBlur(2.5))
    lay.alpha_composite(sh); ImageDraw.Draw(lay).text((10-l,10-t),txt,font=font,fill=(255,255,255,255))
    return lay.rotate(angle,resample=Image.BICUBIC,expand=True), (r-l, b-t)
def make(small,big,out):
    im=base.copy()
    fb=ImageFont.truetype(FB,84)
    # mot principal : centré sur le pinceau corail, réduit si trop long
    size=84
    while ImageFont.truetype(FB,size).getlength(big)>W-260: size-=4
    fb=ImageFont.truetype(FB,size)
    lay,(tw,th)=shadowed(big,fb,0,(90,50,50,90))
    x=int(565-tw/2); y=int(220-th)-0  # bas du texte aligné sur 220
    im.alpha_composite(lay,(x-10,y-10))
    im.alpha_composite(rays,(x+tw-RX+6,220-RY))
    fs=ImageFont.truetype(FM,50)
    lay2,(sw,sh)=shadowed(small,fs,3,(30,30,60,170))
    im.alpha_composite(lay2,(int(272-lay2.width/2),int(80-lay2.height/2)))
    im.save(out)
if __name__=='__main__':
    make(sys.argv[1],sys.argv[2],sys.argv[3])
# Usage : python3 fabriquer_bandeaux.py "ÉTAPE 1" "BUDGET" budget.png
