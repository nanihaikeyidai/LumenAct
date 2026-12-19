from PIL import Image, ImageDraw, ImageFont
import os, shutil
src=os.path.join(os.environ['TEMP'],'lumen_morph_frames_final')
dst=os.path.abspath('preview/tripo_expression_labeled')
os.makedirs(dst,exist_ok=True)
names=['eyebrow_up_L','eyebrow_up_R','eye_close','mouth_smile_1','mouth_a','mouth_i','mouth_u','mouth_e','mouth_o','vrc.v_sil','vrc.v_aa','vrc.v_ou','vrc.v_ih','vrc.v_e','vrc.v_th','vrc.v_nn','vrc.v_dd','vrc.v_kk','vrc.v_ff','vrc.v_ch','vrc.v_rr','vrc.v_ss','eye_wink_1_L','eye_wink_1_R','sp_cheek','sp_tear_default','sp_tear_cool','eye_star','eye_heart']
font=ImageFont.truetype(r'C:\Windows\Fonts\arialbd.ttf',24)
for i in range(1,407):
    im=Image.open(os.path.join(src,'frame_%04d.png'%i)).convert('RGBA')
    j=min((i-1)//14,28)
    overlay=Image.new('RGBA',im.size,(0,0,0,0)); d=ImageDraw.Draw(overlay)
    d.rectangle((0,0,im.width,60),fill=(4,10,20,190))
    d.text((20,15),names[j],font=font,fill=(255,255,255,255))
    Image.alpha_composite(im,overlay).convert('RGB').save(os.path.join(dst,'frame_%04d.jpg'%i),quality=94)
print('Labeled 406 frames')
