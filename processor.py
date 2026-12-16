import os, io, re, json, unicodedata, datetime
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
 W0,H0=im.size; band=int(H0*0.22)
 wm=Image.new('RGB',(W0,H0+band),(255,255,255)); wm.paste(im,(0,band))
 d=ImageDraw.Draw(wm); W,H=wm.size
 logo0=Image.open('logo-tdl.png').convert('RGBA'); lw=int(W*0.24); logo0=logo0.resize((lw,int(logo0.height*lw/logo0.width)))
 wm.paste(logo0,(14,(band-logo0.height)//2),logo0)
 lines=['THÀNH ĐẠT LED - TDL','ZALO: 0986 474 671 - 0919 931 213','0924 734 666 - 0867 933 396']
 cx=int(W*0.62); y=10
 for i,line in enumerate(lines):
  f=font(max(15,int(W*(0.040 if i==0 else 0.029))))
  box=d.textbbox((0,0),line,font=f); d.text((cx-(box[2]-box[0])//2,y),line,font=f,fill=(0,90,160))
  y+=box[3]-box[1]+7
 logo=Image.open('logo-tdl.png').convert('RGBA'); lw=int(W*0.20); logo=logo.resize((lw,int(logo.height*lw/logo.width)))
 wm.paste(logo,(W-lw-12,H-logo.height-12),logo)
 return clean,save(wm),im.size
def main():
 creds=Credentials.from_service_account_info(json.loads(os.environ['GOOGLE_SERVICE_ACCOUNT_JSON']),scopes=['https://www.googleapis.com/auth/spreadsheets'])
 sh=build('sheets','v4',credentials=creds).spreadsheets()
 rows=sh.values().get(spreadsheetId=SHEET_ID,range='Nhap_Anh!A2:D').execute().get('values',[])
 s3=boto3.client('s3',endpoint_url=f"https://{os.environ['R2_ACCOUNT_ID']}.r2.cloudflarestorage.com",aws_access_key_id=os.environ['R2_ACCESS_KEY_ID'],aws_secret_access_key=os.environ['R2_SECRET_ACCESS_KEY'],region_name='auto')
 public=os.environ.get('R2_PUBLIC_URL','').rstrip('/')
 for i,row in enumerate(rows,2):
  if len(row)<2 or (len(row)>3 and row[3] in ('DONE','DANG_XU_LY')): continue
  name,url=row[0],row[1]
  sh.values().update(spreadsheetId=SHEET_ID,range=f'Nhap_Anh!D{i}',valueInputOption='RAW',body={'values':[['DANG_XU_LY']]}).execute()
  try:
   r=requests.get(url,timeout=30,headers={'User-Agent':'Mozilla/5.0'}); r.raise_for_status()
   clean,marked,size=process(r.content,name); label,folder,watt=classify(name)
   base=f"{PREFIX}/{folder}/{(watt.lower()+'/' if watt else '')}{slug(name)}"
   links=[]
   for suffix,data in [('-chua-logo.webp',clean),('-co-logo.webp',marked)]:
    key=base+suffix; s3.put_object(Bucket=BUCKET,Key=key,Body=data,ContentType='image/webp'); links.append(f"{public}/{key}" if public else key)
   now=datetime.datetime.now().strftime('%d/%m/%Y %H:%M')
   sh.values().append(spreadsheetId=SHEET_ID,range='Kho_Anh!A:N',valueInputOption='RAW',body={'values':[[slug(name),name,label,watt,'','',url,links[0],links[1],f'{size[0]}x{size[1]}',round(len(marked)/1024),name,'DONE',now]]}).execute()
   sh.values().update(spreadsheetId=SHEET_ID,range=f'Nhap_Anh!D{i}',valueInputOption='RAW',body={'values':[['DONE']]}).execute()
  except Exception as e:
   sh.values().update(spreadsheetId=SHEET_ID,range=f'Nhap_Anh!D{i}',valueInputOption='RAW',body={'values':[[f'LOI: {e}'[:200]]]}).execute()
if __name__=='__main__': main()
