import os, io, re, json, unicodedata, datetime, base64, tarfile, glob
import requests
from PIL import Image, ImageDraw, ImageFont
import boto3
from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build

SHEET_ID=os.environ['SHEET_ID']; BUCKET='tdl-images'; PREFIX='kho-anh-tdl'
def slug(s):
 s=unicodedata.normalize('NFD',s.lower()); s=''.join(c for c in s if unicodedata.category(c)!='Mn')
 return re.sub(r'[^a-z0-9]+','-',s).strip('-')[:48].rstrip('-') or 'anh'
def classify(name):
 n=name.lower(); watt=(re.search(r'(\d+)\s*w',n) or [None,''])[1]
 cats=[('Đèn đường LED','den-duong-led',['đèn đường','street']),('Đèn pha LED','den-pha-led',['đèn pha','flood','module']),('Đèn nhà xưởng UFO','den-nha-xuong',['ufo','nhà xưởng']),('Đèn chiếu cây','den-chieu-cay',['chiếu cây','sân vườn']),('Nguồn Driver LED','nguon-driver-led',['driver','nguồn','lifud','philips','done','inventronics']),('Đèn năng lượng mặt trời','den-nang-luong-mat-troi',['năng lượng mặt trời','solar'])]
 for label,folder,keys in cats:
  if any(k in n for k in keys): return label,folder,(watt+'W' if watt else '')
 return 'Khác','khac',(watt+'W' if watt else '')
def font(size):
 for p in ['/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf']:
  if os.path.exists(p): return ImageFont.truetype(p,size)
 return ImageFont.load_default()
def process(data,name):
 im=Image.open(io.BytesIO(data)).convert('RGB'); im.thumbnail((1000,1000))
 def save(img):
  q=80
  while q>=40:
   b=io.BytesIO(); img.save(b,'WEBP',quality=q)
   if b.tell()<=200*1024 or q==40: return b.getvalue()
   q-=10
 clean=save(im)
 W0,H0=im.size
 edge=[im.getpixel((x,y)) for x in range(0,W0,max(1,W0//20)) for y in (2,H0-3)]+[im.getpixel((x,y)) for y in range(0,H0,max(1,H0//20)) for x in (2,W0-3)]
 white=sum(1 for r,g,b in edge if r>235 and g>235 and b>235)/len(edge)
 logo0=Image.open('logo-tdl.png').convert('RGBA'); chu=Image.open('chu-tdl.png').convert('RGBA')
 if white>0.55:
  band=int(H0*0.22); wm=Image.new('RGB',(W0,H0+band),(255,255,255)); wm.paste(im,(0,band)); W=W0
  lw=int(W*0.24); logo=logo0.resize((lw,int(logo0.height*lw/logo0.width))); wm.paste(logo,(int(W*0.06),(band-logo.height)//2),logo)
  cw=int(W*0.62); ch=chu.resize((cw,int(chu.height*cw/chu.width))); wm.paste(ch,(int(W*0.34),(band-ch.height)//2),ch)
 else:
  wm=im.convert('RGBA'); overlay=Image.new('RGBA',wm.size,(0,0,0,0)); d=ImageDraw.Draw(overlay)
  bw,bh=int(W0*0.60),int(H0*0.11); x,y=(W0-bw)//2,H0-bh-int(H0*0.03)
  d.rounded_rectangle([x,y,x+bw,y+bh],radius=bh//3,fill=(255,255,255,135))
  lw=int(bw*0.28); logo=logo0.resize((lw,int(logo0.height*lw/logo0.width))); overlay.paste(logo,(x+int(bw*0.04),y+(bh-logo.height)//2),logo)
  cw=int(bw*0.62); ch=chu.resize((cw,int(chu.height*cw/chu.width))); overlay.paste(ch,(x+int(bw*0.35),y+(bh-ch.height)//2),ch)
  wm=Image.alpha_composite(wm,overlay).convert('RGB')
 return clean,save(wm),im.size

def upload_chipled_bundle(s3):
 bundles=sorted(glob.glob('chipled-r2/*.tgz.b64'))
 for bundle in bundles:
  raw=base64.b64decode(open(bundle).read())
  tf=tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz')
  n=0
  for m in tf.getmembers():
   if not m.isfile() or not m.name.endswith('.webp'): continue
   key=m.name.lstrip('./')
   try:
    s3.head_object(Bucket=BUCKET,Key=key); continue
   except Exception:
    pass
   data=tf.extractfile(m).read()
   s3.put_object(Bucket=BUCKET,Key=key,Body=data,ContentType='image/webp',CacheControl='public, max-age=31536000')
   n+=1; print('chipled uploaded',key)
  print('chipled bundle uploaded',n)

def upload_nguondone_bundle(s3):
 bundle='nguondone-r2/images.tgz.b64'
 if not os.path.exists(bundle): return
 raw=base64.b64decode(open(bundle).read())
 tf=tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz')
 n=0
 for m in tf.getmembers():
  if not m.isfile() or not m.name.endswith('.webp'): continue
  key=m.name.lstrip('./')
  try:
   s3.head_object(Bucket=BUCKET,Key=key); continue
  except Exception:
   pass
  data=tf.extractfile(m).read()
  s3.put_object(Bucket=BUCKET,Key=key,Body=data,ContentType='image/webp',CacheControl='public, max-age=31536000')
  n+=1; print('nguondone uploaded',key)
 print('nguondone bundle uploaded',n)

def upload_nguonphilips_bundle(s3):
 bundles=sorted(glob.glob('nguon-philips/*.tgz.b64'))
 for bundle in bundles:
  raw=base64.b64decode(open(bundle).read())
  tf=tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz')
  n=0
  for m in tf.getmembers():
   if not m.isfile() or not m.name.endswith('.webp'): continue
   key=m.name.lstrip('./')
   try:
    s3.head_object(Bucket=BUCKET,Key=key); continue
   except Exception:
    pass
   data=tf.extractfile(m).read()
   s3.put_object(Bucket=BUCKET,Key=key,Body=data,ContentType='image/webp',CacheControl='public, max-age=31536000')
   n+=1; print('nguon-philips uploaded',key)
  print('nguon-philips bundle uploaded',bundle,n)

def upload_nguonled_bundle(s3):
 bundles=sorted(glob.glob('nguon-led/*.tgz.b64'))
 for bundle in bundles:
  raw=base64.b64decode(open(bundle).read())
  tf=tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz')
  n=0
  for m in tf.getmembers():
   if not m.isfile() or not m.name.endswith('.webp'): continue
   key=m.name.lstrip('./')
   try:
    s3.head_object(Bucket=BUCKET,Key=key); continue
   except Exception:
    pass
   data=tf.extractfile(m).read()
   s3.put_object(Bucket=BUCKET,Key=key,Body=data,ContentType='image/webp',CacheControl='public, max-age=31536000')
   n+=1; print('nguon-led uploaded',key)
  print('nguon-led bundle uploaded',bundle,n)


def upload_denmodule_bundle(s3):
 bundles=sorted(glob.glob('den-module/*.tgz.b64'))
 for bundle in bundles:
  raw=base64.b64decode(open(bundle).read())
  tf=tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz')
  n=0
  for m in tf.getmembers():
   if not m.isfile() or not m.name.endswith('.webp'): continue
   key=m.name.lstrip('./')
   try:
    s3.head_object(Bucket=BUCKET,Key=key); continue
   except Exception:
    pass
   data=tf.extractfile(m).read()
   s3.put_object(Bucket=BUCKET,Key=key,Body=data,ContentType='image/webp',CacheControl='public, max-age=31536000')
   n+=1; print('den-module uploaded',key)
  print('den-module bundle uploaded',bundle,n)


def upload_dennhaxuong_bundle(s3):
 bundles=sorted(glob.glob('den-nha-xuong/*.tgz.b64'))
 for bundle in bundles:
  raw=base64.b64decode(open(bundle).read())
  tf=tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz')
  n=0
  for m in tf.getmembers():
   if not m.isfile() or not m.name.endswith('.webp'): continue
   key=m.name.lstrip('./')
   try:
    s3.head_object(Bucket=BUCKET,Key=key); continue
   except Exception:
    pass
   data=tf.extractfile(m).read()
   s3.put_object(Bucket=BUCKET,Key=key,Body=data,ContentType='image/webp',CacheControl='public, max-age=31536000')
   n+=1; print('den-nha-xuong uploaded',key)
  print('den-nha-xuong bundle uploaded',bundle,n)

def upload_nguoninventronics_bundle(s3):
 bundles=sorted(glob.glob('nguon-inventronics/*.tgz.b64'))
 for bundle in bundles:
  raw=base64.b64decode(open(bundle).read())
  tf=tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz')
  n=0
  for m in tf.getmembers():
   if not m.isfile() or not m.name.endswith('.webp'): continue
   key=m.name.lstrip('./')
   try:
    s3.head_object(Bucket=BUCKET,Key=key); continue
   except Exception:
    pass
   data=tf.extractfile(m).read()
   s3.put_object(Bucket=BUCKET,Key=key,Body=data,ContentType='image/webp',CacheControl='public, max-age=31536000')
   n+=1; print('nguon-inventronics uploaded',key)
  print('nguon-inventronics bundle uploaded',bundle,n)


def upload_nguonmeanwell_bundle(s3):
 bundles=sorted(glob.glob('nguon-meanwell/*.tgz.b64'))
 for bundle in bundles:
  raw=base64.b64decode(open(bundle).read())
  tf=tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz')
  n=0
  for m in tf.getmembers():
   if not m.isfile() or not m.name.endswith('.webp'): continue
   key=m.name.lstrip('./')
   try:
    s3.head_object(Bucket=BUCKET,Key=key); continue
   except Exception:
    pass
   data=tf.extractfile(m).read()
   s3.put_object(Bucket=BUCKET,Key=key,Body=data,ContentType='image/webp',CacheControl='public, max-age=31536000')
   n+=1; print('nguon-meanwell uploaded',key)
  print('nguon-meanwell bundle uploaded',bundle,n)


def upload_nguonosram_bundle(s3):
 bundles=sorted(glob.glob('nguon-osram/*.tgz.b64'))
 for bundle in bundles:
  raw=base64.b64decode(open(bundle).read())
  tf=tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz')
  n=0
  for m in tf.getmembers():
   if not m.isfile() or not m.name.endswith('.webp'): continue
   key=m.name.lstrip('./')
   try:
    s3.head_object(Bucket=BUCKET,Key=key); continue
   except Exception:
    pass
   data=tf.extractfile(m).read()
   s3.put_object(Bucket=BUCKET,Key=key,Body=data,ContentType='image/webp',CacheControl='public, max-age=31536000')
   n+=1; print('nguon-osram uploaded',key)
  print('nguon-osram bundle uploaded',bundle,n)

def upload_nguontridonic_bundle(s3):
 bundles=sorted(glob.glob('nguon-tridonic/*.tgz.b64'))
 for bundle in bundles:
  raw=base64.b64decode(open(bundle).read())
  tf=tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz')
  n=0
  for m in tf.getmembers():
   if not m.isfile() or not m.name.endswith('.webp'): continue
   key=m.name.lstrip('./')
   try:
    s3.head_object(Bucket=BUCKET,Key=key); continue
   except Exception:
    pass
   data=tf.extractfile(m).read()
   s3.put_object(Bucket=BUCKET,Key=key,Body=data,ContentType='image/webp',CacheControl='public, max-age=31536000')
   n+=1; print('nguon-tridonic uploaded',key)
  print('nguon-tridonic bundle uploaded',bundle,n)


def upload_denduong_bundle(s3):
 bundles=sorted(glob.glob('den-duong/*.tgz.b64'))
 for bundle in bundles:
  raw=base64.b64decode(open(bundle).read())
  tf=tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz')
  n=0
  for m in tf.getmembers():
   if not m.isfile() or not m.name.endswith('.webp'): continue
   key=m.name.lstrip('./')
   try:
    s3.head_object(Bucket=BUCKET,Key=key); continue
   except Exception:
    pass
   data=tf.extractfile(m).read()
   s3.put_object(Bucket=BUCKET,Key=key,Body=data,ContentType='image/webp',CacheControl='public, max-age=31536000')
   n+=1; print('den-duong uploaded',key)
  print('den-duong bundle uploaded',bundle,n)


def upload_nguonlifud_bundle(s3):
 bundles=sorted(glob.glob('nguon-lifud/*.tgz.b64'))
 for bundle in bundles:
  raw=base64.b64decode(open(bundle).read())
  tf=tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz')
  n=0
  for m in tf.getmembers():
   if not m.isfile() or not m.name.endswith('.webp'): continue
   key=m.name.lstrip('./')
   try:
    s3.head_object(Bucket=BUCKET,Key=key); continue
   except Exception:
    pass
   data=tf.extractfile(m).read()
   s3.put_object(Bucket=BUCKET,Key=key,Body=data,ContentType='image/webp',CacheControl='public, max-age=31536000')
   n+=1; print('nguon-lifud uploaded',key)
  print('nguon-lifud bundle uploaded',bundle,n)

def upload_dennangluong_bundle(s3):
 bundles=sorted(glob.glob('den-nang-luong/*.tgz.b64'))
 for bundle in bundles:
  raw=base64.b64decode(open(bundle).read())
  tf=tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz')
  n=0
  for m in tf.getmembers():
   if not m.isfile() or not m.name.endswith('.webp'): continue
   key=m.name.lstrip('./')
   try:
    s3.head_object(Bucket=BUCKET,Key=key); continue
   except Exception:
    pass
   data=tf.extractfile(m).read()
   s3.put_object(Bucket=BUCKET,Key=key,Body=data,ContentType='image/webp',CacheControl='public, max-age=31536000')
   n+=1; print('den-nang-luong uploaded',key)
  print('den-nang-luong bundle uploaded',bundle,n)


def upload_densanvuon_bundle(s3):
 bundles=sorted(glob.glob('den-san-vuon/*.tgz.b64'))
 for bundle in bundles:
  raw=base64.b64decode(open(bundle).read())
  tf=tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz')
  n=0
  for m in tf.getmembers():
   if not m.isfile() or not m.name.endswith('.webp'): continue
   key=m.name.lstrip('./')
   try:
    s3.head_object(Bucket=BUCKET,Key=key); continue
   except Exception:
    pass
   data=tf.extractfile(m).read()
   s3.put_object(Bucket=BUCKET,Key=key,Body=data,ContentType='image/webp',CacheControl='public, max-age=31536000')
   n+=1; print('den-san-vuon uploaded',key)
  print('den-san-vuon bundle uploaded',bundle,n)


def upload_nguonmoso_bundle(s3):
 bundles=sorted(glob.glob('nguon-moso/*.tgz.b64'))
 for bundle in bundles:
  raw=base64.b64decode(open(bundle).read())
  tf=tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz')
  n=0
  for m in tf.getmembers():
   if not m.isfile() or not m.name.endswith('.webp'): continue
   key=m.name.lstrip('./')
   try:
    s3.head_object(Bucket=BUCKET,Key=key); continue
   except Exception:
    pass
   data=tf.extractfile(m).read()
   s3.put_object(Bucket=BUCKET,Key=key,Body=data,ContentType='image/webp',CacheControl='public, max-age=31536000')
   n+=1; print('nguon-moso uploaded',key)
  print('nguon-moso bundle uploaded',bundle,n)

def upload_nguon12v24v_bundle(s3):
 bundles=sorted(glob.glob('nguon-12v24v/*.tgz.b64'))
 for bundle in bundles:
  raw=base64.b64decode(open(bundle).read())
  tf=tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz')
  n=0
  for m in tf.getmembers():
   if not m.isfile() or not m.name.endswith('.webp'): continue
   key=m.name.lstrip('./')
   try:
    s3.head_object(Bucket=BUCKET,Key=key); continue
   except Exception:
    pass
   data=tf.extractfile(m).read()
   s3.put_object(Bucket=BUCKET,Key=key,Body=data,ContentType='image/webp',CacheControl='public, max-age=31536000')
   n+=1; print('nguon-12v24v uploaded',key)
  print('nguon-12v24v bundle uploaded',bundle,n)

def upload_densanthethao_bundle(s3):
 bundles=sorted(glob.glob('den-san-the-thao/*.tgz.b64'))
 for bundle in bundles:
  raw=base64.b64decode(open(bundle).read())
  tf=tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz')
  n=0
  for m in tf.getmembers():
   if not m.isfile() or not m.name.endswith('.webp'): continue
   key=m.name.lstrip('./')
   try:
    s3.head_object(Bucket=BUCKET,Key=key); continue
   except Exception:
    pass
   data=tf.extractfile(m).read()
   s3.put_object(Bucket=BUCKET,Key=key,Body=data,ContentType='image/webp',CacheControl='public, max-age=31536000')
   n+=1; print('den-san-the-thao uploaded',key)
  print('den-san-the-thao bundle uploaded',bundle,n)

def upload_hknlmt_bundle(s3):
 bundles=sorted(glob.glob('hk-nlmt/*.tgz.b64'))
 for bundle in bundles:
  raw=base64.b64decode(open(bundle).read())
  tf=tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz')
  n=0
  for m in tf.getmembers():
   if not m.isfile() or not m.name.endswith('.webp'): continue
   key=m.name.lstrip('./')
   try:
    s3.head_object(Bucket=BUCKET,Key=key); continue
   except Exception:
    pass
   data=tf.extractfile(m).read()
   s3.put_object(Bucket=BUCKET,Key=key,Body=data,ContentType='image/webp',CacheControl='public, max-age=31536000')
   n+=1; print('hk-nlmt uploaded',key)
  print('hk-nlmt bundle uploaded',bundle,n)

def upload_pin_bundle(s3):
 bundles=sorted(glob.glob('pin/*.tgz.b64'))
 for bundle in bundles:
  raw=base64.b64decode(open(bundle).read())
  tf=tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz')
  n=0
  for m in tf.getmembers():
   if not m.isfile() or not m.name.endswith('.webp'): continue
   key=m.name.lstrip('./')
   try:
    s3.head_object(Bucket=BUCKET,Key=key); continue
   except Exception:
    pass
   data=tf.extractfile(m).read()
   s3.put_object(Bucket=BUCKET,Key=key,Body=data,ContentType='image/webp',CacheControl='public, max-age=31536000')
   n+=1; print('pin uploaded',key)
  print('pin bundle uploaded',bundle,n)

def upload_mkh50_bundle(s3):
 bundles=sorted(glob.glob('mkh50/*.tgz.b64'))
 for bundle in bundles:
  raw=base64.b64decode(open(bundle).read())
  tf=tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz')
  n=0
  for m in tf.getmembers():
   if not m.isfile() or not m.name.endswith('.webp'): continue
   key=m.name.lstrip('./')
   try:
    s3.head_object(Bucket=BUCKET,Key=key); continue
   except Exception:
    pass
   data=tf.extractfile(m).read()
   s3.put_object(Bucket=BUCKET,Key=key,Body=data,ContentType='image/webp',CacheControl='public, max-age=31536000')
   n+=1; print('mkh50 uploaded',key)
  print('mkh50 bundle uploaded',bundle,n)

def upload_bang_gia_2027_bundle(s3):
 bundles=sorted(glob.glob('bang-gia-2027/*.tgz.b64'))
 for bundle in bundles:
  raw=base64.b64decode(open(bundle).read())
  tf=tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz')
  n=0
  for m in tf.getmembers():
   if not m.isfile() or not m.name.endswith('.webp'): continue
   key=m.name.lstrip('./')
   try:
    s3.head_object(Bucket=BUCKET,Key=key); continue
   except Exception:
    pass
   data=tf.extractfile(m).read()
   s3.put_object(Bucket=BUCKET,Key=key,Body=data,ContentType='image/webp',CacheControl='public, max-age=31536000')
   n+=1; print('bang-gia-2027 uploaded',key)
  print('bang-gia-2027 bundle uploaded',bundle,n)

def upload_mkh_hero_bundle(s3):
 bundles=sorted(glob.glob('mkh-hero/*.tgz.b64'))
 for bundle in bundles:
  raw=base64.b64decode(open(bundle).read())
  tf=tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz')
  n=0
  for m in tf.getmembers():
   if not m.isfile() or not m.name.endswith('.webp'): continue
   key=m.name.lstrip('./')
   try:
    s3.head_object(Bucket=BUCKET,Key=key); continue
   except Exception:
    pass
   data=tf.extractfile(m).read()
   s3.put_object(Bucket=BUCKET,Key=key,Body=data,ContentType='image/webp',CacheControl='public, max-age=31536000')
   n+=1; print('mkh-hero uploaded',key)
  print('mkh-hero bundle uploaded',bundle,n)

def upload_dendandung_bundle(s3):
 bundles=sorted(glob.glob('den-dan-dung/*.tgz.b64'))
 for bundle in bundles:
  raw=base64.b64decode(open(bundle).read())
  tf=tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz')
  n=0
  for m in tf.getmembers():
   if not m.isfile() or not m.name.endswith('.webp'): continue
   key=m.name.lstrip('./')
   try:
    s3.head_object(Bucket=BUCKET,Key=key); continue
   except Exception:
    pass
   data=tf.extractfile(m).read()
   s3.put_object(Bucket=BUCKET,Key=key,Body=data,ContentType='image/webp',CacheControl='public, max-age=31536000')
   n+=1; print('den-dan-dung uploaded',key)
  print('den-dan-dung bundle uploaded',bundle,n)

def upload_hero_rest_bundle(s3):
 bundles=sorted(glob.glob('hero-rest/*.tgz.b64'))
 for bundle in bundles:
  raw=base64.b64decode(open(bundle).read())
  tf=tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz')
  n=0
  for m in tf.getmembers():
   if not m.isfile() or not m.name.endswith('.webp'): continue
   key=m.name.lstrip('./')
   try:
    s3.head_object(Bucket=BUCKET,Key=key); continue
   except Exception:
    pass
   data=tf.extractfile(m).read()
   s3.put_object(Bucket=BUCKET,Key=key,Body=data,ContentType='image/webp',CacheControl='public, max-age=31536000')
   n+=1; print('hero-rest uploaded',key)
  print('hero-rest bundle uploaded',bundle,n)

def upload_psh_nlmt_bundle(s3):
 bundles=sorted(glob.glob('psh-nlmt/*.tgz.b64'))
 for bundle in bundles:
  raw=base64.b64decode(open(bundle).read())
  tf=tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz')
  n=0
  for m in tf.getmembers():
   if not m.isfile() or not m.name.endswith('.webp'): continue
   key=m.name.lstrip('./')
   try:
    s3.head_object(Bucket=BUCKET,Key=key); continue
   except Exception:
    pass
   data=tf.extractfile(m).read()
   s3.put_object(Bucket=BUCKET,Key=key,Body=data,ContentType='image/webp',CacheControl='public, max-age=31536000')
   n+=1; print('psh-nlmt uploaded',key)
  print('psh-nlmt bundle uploaded',bundle,n)

def upload_pin_xiaony_bundle(s3):
 bundles=sorted(glob.glob('pin-xiaony/*.tgz.b64'))
 for bundle in bundles:
  raw=base64.b64decode(open(bundle).read())
  tf=tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz')
  n=0
  for m in tf.getmembers():
   if not m.isfile() or not m.name.endswith('.webp'): continue
   key=m.name.lstrip('./')
   try:
    s3.head_object(Bucket=BUCKET,Key=key); continue
   except Exception:
    pass
   data=tf.extractfile(m).read()
   s3.put_object(Bucket=BUCKET,Key=key,Body=data,ContentType='image/webp',CacheControl='public, max-age=31536000')
   n+=1; print('pin-xiaony uploaded',key)
  print('pin-xiaony bundle uploaded',bundle,n)


def upload_linh_kien_20270102_bundle(s3):
 bundles=sorted(glob.glob('linh-kien-20270102/*.tgz.b64'))
 for bundle in bundles:
  raw=base64.b64decode(open(bundle).read())
  tf=tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz')
  n=0
  for m in tf.getmembers():
   if not m.isfile() or not m.name.endswith('.webp'): continue
   key=m.name.lstrip('./')
   try:
    s3.head_object(Bucket=BUCKET,Key=key); continue
   except Exception:
    pass
   data=tf.extractfile(m).read()
   s3.put_object(Bucket=BUCKET,Key=key,Body=data,ContentType='image/webp',CacheControl='public, max-age=31536000')
   n+=1; print('linh-kien-20270102 uploaded',key)
  print('linh-kien-20270102 bundle uploaded',bundle,n)


def upload_philips_20270102_bundle(s3):
 bundles=sorted(glob.glob('philips-20270102/*.tgz.b64'))
 for bundle in bundles:
  raw=base64.b64decode(open(bundle).read())
  tf=tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz')
  n=0
  for m in tf.getmembers():
   if not m.isfile() or not m.name.endswith('.webp'): continue
   key=m.name.lstrip('./')
   try:
    s3.head_object(Bucket=BUCKET,Key=key); continue
   except Exception:
    pass
   data=tf.extractfile(m).read()
   s3.put_object(Bucket=BUCKET,Key=key,Body=data,ContentType='image/webp',CacheControl='public, max-age=31536000')
   n+=1; print('philips-20270102 uploaded',key)
  print('philips-20270102 bundle uploaded',bundle,n)


def main():
 creds=Credentials.from_service_account_info(json.loads(os.environ['GOOGLE_SERVICE_ACCOUNT_JSON']),scopes=['https://www.googleapis.com/auth/spreadsheets'])
 sh=build('sheets','v4',credentials=creds).spreadsheets()
 rows=sh.values().get(spreadsheetId=SHEET_ID,range='Nhap_Anh!A2:E').execute().get('values',[]); existing=set(r[0] for r in sh.values().get(spreadsheetId=SHEET_ID,range='Kho_Anh!A2:A').execute().get('values',[]) if r)
 s3=boto3.client('s3',endpoint_url=f"https://{os.environ['R2_ACCOUNT_ID']}.r2.cloudflarestorage.com",aws_access_key_id=os.environ['R2_ACCESS_KEY_ID'],aws_secret_access_key=os.environ['R2_SECRET_ACCESS_KEY'],region_name='auto')
 public=os.environ.get('R2_PUBLIC_URL','').rstrip('/')
 upload_chipled_bundle(s3)
 upload_nguondone_bundle(s3)
 upload_nguonphilips_bundle(s3); upload_nguonled_bundle(s3); upload_denmodule_bundle(s3); upload_dennhaxuong_bundle(s3); upload_nguoninventronics_bundle(s3)
 upload_nguonmeanwell_bundle(s3)
 upload_nguonosram_bundle(s3)
 upload_nguontridonic_bundle(s3)
 upload_denduong_bundle(s3)
 upload_nguonlifud_bundle(s3)
 upload_dennangluong_bundle(s3)
 upload_densanvuon_bundle(s3)
 upload_nguonmoso_bundle(s3)
 upload_nguon12v24v_bundle(s3)
 upload_densanthethao_bundle(s3)
 upload_hknlmt_bundle(s3)
 upload_pin_bundle(s3)
 upload_mkh50_bundle(s3)
 upload_bang_gia_2027_bundle(s3)
 upload_mkh_hero_bundle(s3)
 upload_dendandung_bundle(s3)
 upload_hero_rest_bundle(s3)
 upload_psh_nlmt_bundle(s3)
 upload_pin_xiaony_bundle(s3)
 upload_linh_kien_20270102_bundle(s3)
 upload_philips_20270102_bundle(s3)
 for i,row in enumerate(rows,2):
  if len(row)<2 or (len(row)>3 and row[3] in ('DONE','DANG_XU_LY')): continue
  name,url=row[0],row[1]; loai=row[4] if len(row)>4 else ''
  sh.values().update(spreadsheetId=SHEET_ID,range=f'Nhap_Anh!D{i}',valueInputOption='RAW',body={'values':[['DANG_XU_LY']]}).execute()
  try:
   r=requests.get(url,timeout=30,headers={'User-Agent':'Mozilla/5.0'}); r.raise_for_status()
   clean,marked,size=process(r.content,name); label,folder,watt=classify(name); label,folder=(loai,{'Đèn đường LED':'den-duong-led','Đèn pha LED':'den-pha-led','Đèn nhà xưởng UFO':'den-nha-xuong','Đèn chiếu cây':'den-chieu-cay','Nguồn Driver LED':'nguon-driver-led','Đèn năng lượng mặt trời':'den-nang-luong-mat-troi'}.get(loai,slug(loai) if slug(loai)!='anh' else 'khac')) if loai else (label,folder)
   code=next(c for c in [slug(name)]+[f"{slug(name)}-{i}" for i in range(2,100)] if c not in existing); existing.add(code); base=f"{PREFIX}/{folder}/{(watt.lower()+'/' if watt else '')}{code}"
   links=[]
   for suffix,data in [('-chua-logo.webp',clean),('-co-logo.webp',marked)]:
    key=base+suffix; s3.put_object(Bucket=BUCKET,Key=key,Body=data,ContentType='image/webp'); links.append(f"{public}/{key}" if public else key)
   now=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=7))).strftime('%d/%m/%Y %H:%M')
   sh.values().append(spreadsheetId=SHEET_ID,range='Kho_Anh!A:N',valueInputOption='RAW',body={'values':[[code,name,label,watt,'','',url,links[0],links[1],f'{size[0]}x{size[1]}',round(len(marked)/1024),name,'DONE',now]]}).execute()
   sh.batchUpdate(spreadsheetId=SHEET_ID,body={'requests':[{'repeatCell':{'range':{'sheetId':[x['properties']['sheetId'] for x in sh.get(spreadsheetId=SHEET_ID).execute()['sheets'] if x['properties']['title']=='Kho_Anh'][0],'startRowIndex':1,'startColumnIndex':6,'endColumnIndex':9},'cell':{'userEnteredFormat':{'numberFormat':{'type':'TEXT'},'textFormat':{'link':None,'underline':False}}},'fields':'userEnteredFormat.numberFormat,userEnteredFormat.textFormat'}}]}).execute()
   sh.values().update(spreadsheetId=SHEET_ID,range=f'Nhap_Anh!D{i}',valueInputOption='RAW',body={'values':[['DONE']]}).execute()
  except Exception as e:
   sh.values().update(spreadsheetId=SHEET_ID,range=f'Nhap_Anh!D{i}',valueInputOption='RAW',body={'values':[[f'LOI: {e}'[:200]]]}).execute()
if __name__=='__main__': main()
