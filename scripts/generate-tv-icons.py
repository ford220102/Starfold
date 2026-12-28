#!/usr/bin/env python3
"""Original edition-specific Apple TV art with rendered layered lighting.

The repository stores the rendered PNGs; building an IPA does not require Pillow.
No external logos or imagery are used. Run only when updating the artwork.
"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter
import math

ROOT=Path(__file__).resolve().parents[1]
SIZE=(1280,768)


def canvas(): return Image.new('RGBA',SIZE,(0,0,0,0))


def tone(mask,top,bottom):
    im=canvas();d=ImageDraw.Draw(im)
    box=mask.getbbox()
    if not box:return im
    for y in range(box[1],box[3]):
        u=(y-box[1])/max(1,box[3]-box[1]-1)
        c=tuple(round(a*(1-u)+b*u) for a,b in zip(top,bottom))
        d.line((box[0],y,box[2],y),fill=(*c,255))
    im.putalpha(mask);return im


def shadow(mask,color,blur,offset=(0,0)):
    shifted=Image.new('L',SIZE);shifted.paste(mask,offset)
    shifted=shifted.filter(ImageFilter.GaussianBlur(blur)).point(lambda a: round(a*color[3]/255))
    im=Image.new('RGBA',SIZE,(*color[:3],0));im.putalpha(shifted);return im


def path_mask(points,transform):
    # Cubic Bézier outline sampled at high resolution, then antialiased at export.
    start,segments=points; p=start; coords=[transform(*p)]
    for a,b,c in segments:
        for i in range(1,25):
            t=i/24; u=1-t
            coords.append(transform(u**3*p[0]+3*u*u*t*a[0]+3*u*t*t*b[0]+t**3*c[0],u**3*p[1]+3*u*u*t*a[1]+3*u*t*t*b[1]+t**3*c[1]))
        p=c
    mask=Image.new('L',SIZE);ImageDraw.Draw(mask).polygon(coords,fill=255);return mask


def around(draw,x,y,r,fill,outline=None,width=1):draw.ellipse((x-r,y-r,x+r,y+r),fill=fill,outline=outline,width=width)


def controller(center,scale,accent,dark):
    cx,cy=center
    T=lambda x,y:(round(cx+(x-350)*scale),round(cy+(y-210)*scale))
    outline=((118,100),[((171,64),(226,77),(271,81)),((316,85),(384,85),(429,81)),((478,75),(532,64),(582,100)),((628,133),(656,220),(677,310)),((697,397),(637,424),(594,390)),((558,362),(535,309),(503,295)),((462,276),(417,310),(350,310)),((283,310),(238,276),(197,295)),((165,309),(142,362),(106,390)),((63,424),(3,397),(23,310)),((44,220),(72,133),(118,100))])
    m=path_mask(outline,T); im=shadow(m,(0,0,0,190),32,(0,32)); im=Image.alpha_composite(im,shadow(m,(*accent,100),28))
    im=Image.alpha_composite(im,tone(m,(57,68,82) if dark else (230,240,246),(13,20,31) if dark else (117,137,156)))
    # Thin edge highlight merged with the sculpted silhouette.
    inner=m.filter(ImageFilter.MinFilter(9));edge=Image.new('L',SIZE);edge=Image.eval(ImageChops.subtract(m,inner),lambda a: round(a*.67))
    rim=Image.new('RGBA',SIZE,(*accent,0));rim.putalpha(edge);im=Image.alpha_composite(im,rim)
    d=ImageDraw.Draw(im)
    def rr(box,r,fill,outline=None,width=1):
        a=T(box[0],box[1]);b=T(box[2],box[3]);d.rounded_rectangle((*a,*b),radius=max(1,round(r*scale)),fill=fill,outline=outline,width=max(1,round(width*scale)))
    def ring(x,y,r,fill,outline=None,width=1):
        a,b=T(x,y);around(d,a,b,round(r*scale),fill,outline,max(1,round(width*scale)))
    # Dark recessed wells, real-looking textured caps and color-tipped action buttons.
    for x,y in ((191,174),(448,229)):
        ring(x,y,54,(9,15,24,255),(65,80,95,255),4)
        ring(x,y,42,(30,39,50,255),(11,18,26,255),3)
        ring(x,y-3,35,(48,58,66,255),(81,93,100,255),3)
        for a in range(0,360,24):
            r=29; xx=x+r*math.cos(math.radians(a));yy=y-3+r*math.sin(math.radians(a));ring(xx,yy,1.9,(118,131,136,255))
    # Recessed cross-pad.
    ring(254,244,51,(12,20,29,255),(61,75,89,255),3)
    rr((241,209,267,279),5,(67,79,91,255));rr((219,231,289,257),5,(67,79,91,255))
    # Distinct tactile four-button diamond; restrained color accents.
    for x,y,c in ((508,130,(173,212,87)),(545,167,(211,90,90)),(508,204,(70,178,132)),(471,167,(72,155,227))):
        ring(x,y,21,(11,18,25,255),(48,62,75,255),2);ring(x,y-2,15,(*c,255),(125,150,160,255),1)
        ring(x-4,y-7,3,(230,248,255,190))
    ring(350,112,23,(16,27,36,255),(*accent,255),3);ring(350,112,12,(27,40,49,255),(*accent,255),2)
    rr((348,99,352,110),1,(235,250,255,255))
    rr((314,166,337,178),6,(55,67,77,255));rr((363,166,386,178),6,(55,67,77,255))
    return im


def render(edition):
    remote=edition=='remote'; accent=(65,236,133) if remote else (116,224,91)
    back=canvas();pix=back.load()
    for y in range(SIZE[1]):
        for x in range(SIZE[0]):
            gx=(x/1280-.50)*1.8;gy=(y/768-.45)*2.1;g=math.exp(-(gx*gx+gy*gy)*2.0)
            vignette=max(.35,1-((x/1280-.5)**2+(y/768-.5)**2)*1.0)
            color=(round((5+10*g)*vignette),round((10+47*g)*vignette),round((10+14*g)*vignette)) if remote else (round((6+8*g)*vignette),round((12+51*g)*vignette),round((7+10*g)*vignette))
            pix[x,y]=(*color,255)
    bands=canvas(); d=ImageDraw.Draw(bands)
    # Stage floor with diffuse light; no cheap circles/borders.
    glow=Image.new('L',SIZE); ImageDraw.Draw(glow).ellipse((215,560,1070,708),fill=130)
    bands=Image.alpha_composite(bands,shadow(glow,(*accent,95),65))
    d=ImageDraw.Draw(bands); d.line((210,620,1070,620),fill=(*accent,45),width=2)
    body=canvas()
    if remote:
        m=Image.new('L',SIZE);ImageDraw.Draw(m).rounded_rectangle((280,132,590,573),radius=34,fill=255)
        body=shadow(m,(0,0,0,220),30,(0,25));body=Image.alpha_composite(body,shadow(m,(*accent,100),28))
        body=Image.alpha_composite(body,tone(m,(64,76,77),(11,20,23)))
        d=ImageDraw.Draw(body)
        d.polygon([(530,132),(602,162),(602,548),(530,573)],fill=(11,23,26,255))
        d.line((530,143,530,560),fill=(76,110,101,255),width=2)
        d.rounded_rectangle((302,156,508,194),radius=14,fill=(10,24,27,255))
        for x in range(322,492,17):
            for y in (166,180):around(d,x,y,4,(37,65,56,255))
        d.rounded_rectangle((312,328,322,450),radius=5,fill=(8,15,20,255))
        around(d,482,521,13,(9,21,24,255),(*accent,255),3);around(d,482,521,5,(*accent,255))
        d.line((594,177,594,549),fill=(*accent,110),width=3)
        keys=controller((754,426),.78,accent,False)
    else:
        m=Image.new('L',SIZE);d=ImageDraw.Draw(m)
        d.ellipse((320,260,650,540),fill=255);d.ellipse((460,128,820,526),fill=255);d.ellipse((716,247,985,542),fill=255);d.rounded_rectangle((340,350,966,548),radius=94,fill=255)
        body=shadow(m,(*accent,130),38);body=Image.alpha_composite(body,tone(m,(68,139,191),(17,48,88)))
        edge=ImageChops.subtract(m,m.filter(ImageFilter.MinFilter(7)));rim=Image.new('RGBA',SIZE,(*accent,0));rim.putalpha(edge.point(lambda a:round(a*.85)));body=Image.alpha_composite(body,rim)
        keys=controller((640,437),.80,accent,True)
    return {'Back':back,'Bands':bands,'Body':body,'Keys':keys}


from PIL import ImageChops

if __name__=='__main__':
    for edition in ('remote','cloud'):
        layers=render(edition)
        for kind,n,out_size in (('Large',1,(1280,768)),('Small',1,(400,240)),('Small',2,(800,480))):
            for name,img in layers.items():
                p=ROOT/'Configuration'/'TVIcons'/edition/kind/name/f'image-{n}.png';p.parent.mkdir(parents=True,exist_ok=True);img.resize(out_size,Image.Resampling.LANCZOS).save(p,optimize=True)
    print('Rendered refined original controller artwork in both editions')
