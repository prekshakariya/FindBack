import os, re, json, uuid, math, hmac, hashlib, secrets, mimetypes, base64, smtplib, ssl
from datetime import datetime, timedelta
from difflib import SequenceMatcher
from email.message import EmailMessage
from functools import wraps
from urllib.parse import quote
from flask import Flask, request, jsonify, session, send_from_directory, render_template
from dotenv import load_dotenv
load_dotenv()
import mysql.connector
from mysql.connector import pooling
from werkzeug.security import check_password_hash, generate_password_hash
from PIL import Image, ImageOps
import numpy as np
import cv2
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from geopy.distance import geodesic
from geopy.geocoders import Nominatim
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

ROOT=os.path.dirname(os.path.abspath(__file__))
WEB_DIR=os.path.join(ROOT,"..","frontend","web")
app=Flask(__name__, template_folder=os.path.join(WEB_DIR,"templates"), static_folder=os.path.join(WEB_DIR,"static"), static_url_path="/static")
app.secret_key=os.getenv("FLASK_SECRET_KEY","change-this-secret-before-deployment")
APP_KEY=os.getenv("FB_APP_KEY","findback-demo-key-change-me-in-production")
UPLOAD_DIR=os.path.join(ROOT,"storage","uploads")
LOG_DIR=os.path.join(ROOT,"storage","logs")
os.makedirs(UPLOAD_DIR,exist_ok=True)
os.makedirs(LOG_DIR,exist_ok=True)
DB_CONFIG={"host":os.getenv("DB_HOST","127.0.0.1"),"port":int(os.getenv("DB_PORT","3306")),
           "user":os.getenv("DB_USER","root"),"password":os.getenv("DB_PASSWORD",""),
           "database":os.getenv("DB_NAME","findback")}
pool=None
_schema_ready=False
def db():
    global pool, _schema_ready
    if pool is None:
        pool=pooling.MySQLConnectionPool(pool_name="findback_pool",pool_size=5,**DB_CONFIG)
    con=pool.get_connection()
    if not _schema_ready:
        _schema_ready=True
        cur=con.cursor()
        try:
            cur.execute("""CREATE TABLE IF NOT EXISTS notifications (
                notification_id INT AUTO_INCREMENT PRIMARY KEY,
                user_id INT NOT NULL,
                match_id INT NULL,
                title VARCHAR(150) NOT NULL,
                message TEXT NOT NULL,
                link_view VARCHAR(30) NOT NULL DEFAULT 'dashboard',
                is_read TINYINT NOT NULL DEFAULT 0,
                created_at DATETIME NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""")
            cur.execute("""CREATE TABLE IF NOT EXISTS cashback_rewards (
                reward_id INT AUTO_INCREMENT PRIMARY KEY,
                user_id INT NOT NULL,
                owner_id INT NULL,
                match_id INT NULL,
                points_used INT NOT NULL,
                rate_per_pt DECIMAL(5,2) NOT NULL,
                tier_name VARCHAR(20) NOT NULL,
                amount_inr DECIMAL(10,2) NOT NULL,
                upi_id VARCHAR(100) NOT NULL,
                utr_ref VARCHAR(64) NULL,
                status ENUM('pending','paid','rejected') NOT NULL DEFAULT 'pending',
                admin_id INT NULL,
                notes TEXT NULL,
                created_at DATETIME NOT NULL,
                paid_at DATETIME NULL,
                FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
                FOREIGN KEY (owner_id) REFERENCES users(user_id),
                FOREIGN KEY (match_id) REFERENCES ai_matches(match_id),
                FOREIGN KEY (admin_id) REFERENCES users(user_id)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""")
            for ddl in (
                "ALTER TABLE users ADD COLUMN upi_id VARCHAR(100) NULL AFTER trust_points",
                "ALTER TABLE cashback_rewards ADD COLUMN owner_id INT NULL AFTER user_id",
                "ALTER TABLE cashback_rewards ADD COLUMN match_id INT NULL AFTER owner_id",
                "ALTER TABLE handovers ADD COLUMN reward_amount DECIMAL(10,2) NOT NULL DEFAULT 0.00 AFTER status",
                "ALTER TABLE handovers ADD COLUMN reward_method ENUM('none','upi','cash') NOT NULL DEFAULT 'none' AFTER reward_amount",
                "ALTER TABLE handovers ADD COLUMN reward_upi VARCHAR(100) NULL AFTER reward_method",
                "ALTER TABLE handovers ADD COLUMN reward_utr VARCHAR(64) NULL AFTER reward_upi",
                "ALTER TABLE handovers ADD COLUMN reward_status ENUM('none','pending','paid') NOT NULL DEFAULT 'none' AFTER reward_utr",
            ):
                try: cur.execute(ddl)
                except Exception: pass
            con.commit()
        except Exception:
            pass
        finally:
            cur.close()
    return con
def query(sql, params=(), one=False, commit=False):
    con=db(); cur=con.cursor(dictionary=True)
    try:
        cur.execute(sql,params)
        result=cur.fetchone() if one else cur.fetchall()
        if commit: con.commit()
        return result
    finally:
        cur.close(); con.close()
def execute(sql,params=()):
    con=db(); cur=con.cursor()
    try:
        cur.execute(sql,params); con.commit(); return cur.lastrowid,cur.rowcount
    finally: cur.close(); con.close()
def now(): return datetime.now().strftime("%Y-%m-%d %H:%M:%S")
def fail(message,code=400,**extra): return jsonify({"ok":False,"error":message,**extra}),code
def current_user():
    uid=session.get("uid")
    if not uid:return None
    u=query("SELECT user_id,name,email,phone,role,status,trust_points,upi_id FROM users WHERE user_id=%s",(uid,),True)
    if not u or u["status"]!="active": session.pop("uid",None); return None
    return u
def csrf():
    token=session.setdefault("csrf",secrets.token_hex(32))
    if request.method=="POST" and not hmac.compare_digest(request.headers.get("X-CSRF-Token",""),token):
        return False
    return True
def logged():
    u=current_user()
    if not u:return None,fail("Please log in to continue.",401)
    return u,None
def admin_user():
    u,e=logged()
    if e:return None,e
    if u["role"]!="admin":return None,fail("Administrator access required.",403)
    return u,None
def send_reset_email(to_email,name,otp):
    load_dotenv(os.path.join(ROOT,".env"),override=True)
    smtp_host=os.getenv("SMTP_HOST","").strip()
    if not smtp_host:
        log_path=os.path.join(LOG_DIR,"mail.log")
        with open(log_path,"a",encoding="utf-8") as fh:
            fh.write(f"[{now()}] TO={to_email} NAME={name} RESET_OTP={otp} (expires in 10 minutes)\n")
        return "local",None
    smtp_port=int(os.getenv("SMTP_PORT","587") or "587")
    smtp_user=os.getenv("SMTP_USER","").strip()
    smtp_pass=os.getenv("SMTP_PASSWORD","").strip()
    smtp_from=os.getenv("SMTP_FROM","").strip() or smtp_user or "no-reply@findback.local"
    if smtp_user in ("","your_gmail@gmail.com","youremail@gmail.com") or smtp_pass in ("","your_16_char_app_password","abcdefghijklmnop"):
        return "error","Placeholder SMTP_USER / SMTP_PASSWORD still in .env"
    use_ssl=smtp_port==465 or os.getenv("SMTP_USE_SSL","").strip().lower() in ("1","true","yes")
    msg=EmailMessage()
    msg["Subject"]="FindBack Password Reset Code"
    msg["From"]=smtp_from
    msg["To"]=to_email
    msg.set_content(f"Hi {name or 'User'},\n\nYour FindBack password reset code is: {otp}\n\nThis code expires in 10 minutes.\nIf you did not request a password reset, please ignore this email.\n")
    ctx=ssl.create_default_context()
    try:
        if use_ssl:
            with smtplib.SMTP_SSL(smtp_host,smtp_port,timeout=12,context=ctx) as srv:
                if smtp_user and smtp_pass:srv.login(smtp_user,smtp_pass)
                srv.send_message(msg)
        else:
            with smtplib.SMTP(smtp_host,smtp_port,timeout=12) as srv:
                srv.ehlo()
                srv.starttls(context=ctx)
                srv.ehlo()
                if smtp_user and smtp_pass:srv.login(smtp_user,smtp_pass)
                srv.send_message(msg)
        return "sent",None
    except Exception as ex:
        app.logger.exception("SMTP email delivery failed")
        return "error",str(ex)
def audit(uid,action,details,severity="info"):
    execute("INSERT INTO audit_logs(user_id,action,details,severity,ip_address,created_at) VALUES(%s,%s,%s,%s,%s,%s)",
            (uid,action,details[:2000],severity,request.remote_addr if request else None,now()))
def notify(uid,title,message,link_view="dashboard",match_id=None):
    if not uid:return
    execute("INSERT INTO notifications(user_id,match_id,title,message,link_view,is_read,created_at) VALUES(%s,%s,%s,%s,%s,0,%s)",
            (uid,match_id,title[:150],message[:1000],link_view,now()))
def notify_admins(title,message,link_view="admin",match_id=None):
    admins=query("SELECT user_id FROM users WHERE role='admin' AND status='active'")
    for adm in admins:
        notify(adm["user_id"],title,message,link_view,match_id)
def valid_upi(upi):
    return bool(re.fullmatch(r"[A-Za-z0-9.\-_]{2,}@[A-Za-z0-9.\-]{2,}",str(upi or "").strip()))
def valid_utr(utr):
    return bool(re.fullmatch(r"[A-Za-z0-9]{6,32}",str(utr or "").strip()))
def upi_link(pa,pn,amount,note="FindBack"):
    return f"upi://pay?pa={quote(str(pa).strip())}&pn={quote(str(pn or 'FindBack User').strip())}&am={float(amount):.2f}&cu=INR&tn={quote(str(note).strip())}"
def upi_qr_data_url(uri):
    enc=cv2.QRCodeEncoder_create()
    mat=enc.encode(uri)
    big=cv2.resize(mat,(220,220),interpolation=cv2.INTER_NEAREST)
    big=cv2.copyMakeBorder(big,14,14,14,14,cv2.BORDER_CONSTANT,value=255)
    ok,buf=cv2.imencode(".png",big)
    if not ok:return None
    return "data:image/png;base64,"+base64.b64encode(buf.tobytes()).decode()
def cashback_tier(points):
    p=int(points or 0)
    if p<50:return {"tier":"Locked","rate":0.0,"eligible":False}
    if p<150:return {"tier":"Bronze","rate":0.50,"eligible":True}
    if p<300:return {"tier":"Silver","rate":0.75,"eligible":True}
    return {"tier":"Gold","rate":1.00,"eligible":True}
def cashback_summary_for(u):
    uid=u["user_id"]
    rows=query("""SELECT c.*,fi.name finder_name,fi.email finder_email,l.tracking_id lost_tracking,l.item_name lost_name
      FROM cashback_rewards c JOIN users fi ON fi.user_id=c.user_id
      LEFT JOIN ai_matches m ON m.match_id=c.match_id LEFT JOIN items l ON l.item_id=m.lost_item_id
      WHERE c.owner_id=%s ORDER BY c.reward_id DESC LIMIT 30""",(uid,))
    payouts=[]
    for x in rows:
        uri=upi_link(x["upi_id"],x["finder_name"],float(x["amount_inr"]),f"FindBack-CB-{x['reward_id']}")
        payouts.append({**x,"rate_per_pt":float(x["rate_per_pt"]),"amount_inr":float(x["amount_inr"]),
            "created_at":str(x["created_at"]),"paid_at":str(x["paid_at"]) if x["paid_at"] else None,
            "upi_link":uri,"qr_data_url":upi_qr_data_url(uri) if x["status"]=="pending" else None})
    avail=max(0,int(u.get("trust_points") or 0))
    row=query("SELECT COALESCE(SUM(points_used),0) used FROM cashback_rewards WHERE user_id=%s AND status IN ('pending','paid')",(uid,),True)
    used=int(row["used"] or 0) if row else 0
    t=cashback_tier(avail)
    claims=query("""SELECT c.reward_id,c.owner_id,c.match_id,c.points_used,c.rate_per_pt,c.tier_name,c.amount_inr,c.upi_id,c.utr_ref,c.status,c.notes,c.created_at,c.paid_at,
      ow.name owner_name,l.tracking_id lost_tracking
      FROM cashback_rewards c LEFT JOIN users ow ON ow.user_id=c.owner_id
      LEFT JOIN ai_matches m ON m.match_id=c.match_id LEFT JOIN items l ON l.item_id=m.lost_item_id
      WHERE c.user_id=%s ORDER BY c.reward_id DESC LIMIT 20""",(uid,))
    matches=query("""SELECT m.match_id,l.user_id owner_id,ow.name owner_name,l.tracking_id lost_tracking,l.item_name lost_name
      FROM ai_matches m JOIN items f ON f.item_id=m.found_item_id JOIN items l ON l.item_id=m.lost_item_id
      JOIN users ow ON ow.user_id=l.user_id
      WHERE f.user_id=%s AND m.status IN ('verified','recovered') ORDER BY m.match_id DESC""",(uid,))
    show_finder=(u.get("role")=="finder") or avail>0 or len(claims)>0 or len(matches)>0
    return {
        "role":u.get("role"),"show_finder":bool(show_finder),
        "owner_payouts":payouts,
        "trust_points":avail,"used_points":used,"available_points":avail,
        "tier":t["tier"],"rate":t["rate"],"eligible":t["eligible"],
        "estimated_inr":round(avail*t["rate"],2),
        "upi_id":u.get("upi_id") or "",
        "eligible_matches":matches,
        "tiers":[
            {"name":"Locked","range":"0–49 pts","rate":0.0,"note":"Minimum 50 pts required"},
            {"name":"Bronze","range":"50–149 pts","rate":0.50,"note":"₹0.50 / pt (50 pts = ₹25)"},
            {"name":"Silver","range":"150–299 pts","rate":0.75,"note":"₹0.75 / pt (150 pts = ₹112.50)"},
            {"name":"Gold","range":"300+ pts","rate":1.00,"note":"₹1.00 / pt (300 pts = ₹300)"}
        ],
        "claims":[{**c,"rate_per_pt":float(c["rate_per_pt"]),"amount_inr":float(c["amount_inr"]),"created_at":str(c["created_at"]),"paid_at":str(c["paid_at"]) if c["paid_at"] else None} for c in claims]
    }
def parse_handover_reward(b,finder_id):
    try:amt=round(float(b.get("reward_amount") or 0),2)
    except Exception:return False,"Enter a valid reward amount.",None
    if amt<0 or amt>50000:return False,"Reward amount must be between ₹0 and ₹50,000.",None
    method=str(b.get("reward_method") or ("upi" if amt>0 else "none")).lower()
    if amt==0 or method=="none":
        return True,None,{"amount":0.0,"method":"none","upi":None,"utr":None,"status":"none"}
    if method not in ("upi","cash"):return False,"Choose UPI or Cash for the reward method.",None
    utr=(b.get("reward_utr") or "").strip() or None
    upi=(b.get("reward_upi") or "").strip() or None
    if method=="upi":
        if not upi:
            fu=query("SELECT upi_id FROM users WHERE user_id=%s",(finder_id,),True)
            upi=(fu["upi_id"] if fu else None)
        if not valid_upi(upi):return False,"Enter a valid Finder UPI ID for the UPI reward.",None
        if utr and not valid_utr(utr):return False,"Enter a valid 6–32 character UPI UTR reference.",None
        status="paid" if utr else "pending"
    else:
        upi=None
        status="paid"
    return True,None,{"amount":amt,"method":method,"upi":upi,"utr":utr,"status":status}
def norm(s): return re.sub(r"[^a-z0-9]+"," ",str(s or "").lower()).strip()
def norm_answer(s):
    tokens=[t for t in norm(s).split() if t not in ("a","an","the","my")]
    return " ".join(tokens) if tokens else norm(s)
def enc_key(label): return hashlib.sha256((label+"|"+APP_KEY).encode()).digest()
def decrypt_clue(b64):
    raw=base64.b64decode(b64)
    return AESGCM(enc_key("enc")).decrypt(raw[:12],raw[28:]+raw[12:28],None).decode()
def encrypt_clue(value):
    nonce=os.urandom(12); blob=AESGCM(enc_key("enc")).encrypt(nonce,value.encode(),None)
    return base64.b64encode(nonce+blob[-16:]+blob[:-16]).decode()
def clue_hmac(value):
    return hmac.new(enc_key("mac"),norm(value).encode(),hashlib.sha256).hexdigest()
LANDMARKS={
"GLS University, Ahmedabad":(23.0365,72.5611),"Law Garden, Ahmedabad":(23.0225,72.5583),
"Vijay Cross Road, Navrangpura, Ahmedabad":(23.0418,72.5532),"CG Road, Ahmedabad":(23.0275,72.5587),
"SG Highway, Ahmedabad":(23.0395,72.5070)}
GEO_PLACES={
    "gls university ahmedabad":(23.0365,72.5611),"gls university":(23.0365,72.5611),"gls":(23.0365,72.5611),
    "law garden ahmedabad":(23.0225,72.5583),"law garden":(23.0225,72.5583),"lawgarden":(23.0225,72.5583),
    "vijay cross road navrangpura ahmedabad":(23.0418,72.5532),"vijay cross road":(23.0418,72.5532),
    "navrangpura ahmedabad":(23.0369,72.5567),"navrangpura":(23.0369,72.5567),
    "cg road ahmedabad":(23.0275,72.5587),"cg road":(23.0275,72.5587),"c g road":(23.0275,72.5587),
    "sg highway ahmedabad":(23.0395,72.5070),"sg highway":(23.0395,72.5070),"s g highway":(23.0395,72.5070),
    "gujarat university":(23.0376,72.5446),"ld college":(23.0338,72.5466),"hl college":(23.0352,72.5583),
    "iim ahmedabad":(23.0325,72.5326),"iima":(23.0325,72.5326),
    "vastrapur":(23.0363,72.5293),"vastrapur lake":(23.0392,72.5285),
    "alpha one mall":(23.0402,72.5318),"ahmedabad one mall":(23.0402,72.5318),
    "palladium mall":(23.0581,72.5173),"thaltej":(23.0497,72.5015),
    "bodakdev":(23.0387,72.5117),"satellite":(23.0289,72.5186),
    "prahlad nagar":(23.0121,72.5081),"prahladnagar":(23.0121,72.5081),
    "iscon":(23.0268,72.5063),"shivranjani":(23.0247,72.5318),"nehru nagar":(23.0218,72.5389),
    "ambawadi":(23.0210,72.5469),"paldi":(23.0110,72.5632),"ellisbridge":(23.0216,72.5700),
    "ashram road":(23.0320,72.5703),"income tax":(23.0406,72.5692),"usmanpura":(23.0445,72.5681),
    "memnagar":(23.0468,72.5370),"drive in":(23.0457,72.5342),"naranpura":(23.0554,72.5535),
    "sabarmati riverfront":(23.0273,72.5754),"riverfront":(23.0273,72.5754),"sabarmati":(23.0793,72.5877),
    "maninagar":(22.9962,72.6033),"kankaria":(23.0063,72.6011),"kankaria lake":(23.0063,72.6011),
    "kalupur":(23.0269,72.6013),"railway station":(23.0269,72.6013),"gita mandir":(23.0132,72.5912),
    "bopal":(23.0342,72.4638),"south bopal":(23.0195,72.4685),"gota":(23.0996,72.5426),
    "chandkheda":(23.1095,72.5844),"sola":(23.0660,72.5210),"science city":(23.0715,72.5015),
    "ranip":(23.0757,72.5679),"bapunagar":(23.0384,72.6305),"nikol":(23.0443,72.6606),
    "naroda":(23.0699,72.6537),"airport":(23.0734,72.6266),"sardar vallabhbhai patel airport":(23.0734,72.6266),
    "sindhu bhavan road":(23.0408,72.4979),"sbr":(23.0408,72.4979),"ahmedabad":(23.0225,72.5714),
}
_GEO_CACHE={}
MEETUPS=["GLS University Main Gate Security","Navrangpura Police Chowki","Law Garden Public Cafe"]
CATEGORIES=["Wallet / Purse","Electronics","Documents","Bag","Keys","Other"]
CATEGORY_CLUES={
    "Wallet / Purse":[
        {"label":"1. Inner lining pattern","placeholder":"e.g. Blue inner stripes","question":"What is the inner lining or inside pattern of your wallet / purse?","decoys":["Blue inner stripes","Plain black fabric lining","Red checkered interior","Brown suede inner pocket","Tan leather card divider","Floral printed lining"]},
        {"label":"2. External physical mark","placeholder":"e.g. Small scratch on the right side","question":"Where is the small external physical mark or wear on your wallet / purse?","decoys":["Small scratch on the right side","Faded corner stitching","Scuff mark near the fold","Tiny ink spot on the back","Loose thread along the zipper","Slight crease on the front flap"]},
        {"label":"3. Enclosed personal item","placeholder":"e.g. Small family photograph inside","question":"Which personal item is enclosed inside or attached to your wallet / purse?","decoys":["Small family photograph inside","Folded store receipt","Spare house key in coin pouch","Old bus ticket","Lucky silver coin","Passport-size photo"]},
        {"label":"4. Additional unique identity (not covered above)","placeholder":"e.g. university ID card, metro card or specific receipt","question":"Describe one additional unique detail, card, or mark inside your wallet / purse not listed above.","decoys":[]}
    ],
    "Electronics":[
        {"label":"1. Device / case marking or sticker","placeholder":"e.g. Blue matte case with initials","question":"What marking, sticker, wallpaper or detail is on the device or its case?","decoys":["Plain transparent TPU case","Small anime sticker on the back","Black carbon-fiber skin","Cracked corner on the bumper case","Floral pop-socket attached","Blue matte silicone cover"]},
        {"label":"2. Screen or body scratch / dent","placeholder":"e.g. Hairline crack on top-left corner","question":"Where is the scratch, dent or physical mark on your electronic device?","decoys":["Hairline scratch near top-left corner","Tiny dent near the charging port","Scuff mark around the camera ring","Light scratch across the screen protector","Chipped paint on the bottom edge","Faint mark beside the volume button"]},
        {"label":"3. Accessory or item kept with it","placeholder":"e.g. White braided USB-C cable or SIM pin","question":"What accessory, card or item was kept inside or with the device?","decoys":["White Type-C cable","Metro card tucked inside back cover","Memory card in side slot","Black wired earphones","Spare SIM ejector pin","Folded currency note behind the case"]},
        {"label":"4. Additional unique identity (lock text, wallpaper, serial/engraving)","placeholder":"e.g. lock-screen owner text, photo wallpaper or last 4 digits","question":"Describe one additional unique setting, wallpaper, engraving or identifier for your electronic device.","decoys":[]}
    ],
    "Documents":[
        {"label":"1. Folder, cover or sleeve appearance","placeholder":"e.g. Transparent blue plastic L-folder","question":"What type or colour of folder, sleeve or cover holds the document(s)?","decoys":["Clear transparent L-folder","Blue zippered document pouch","Brown paper envelope","Black leatherette folder","Green plastic button file","Unfolded loose sheets"]},
        {"label":"2. Fold, stamp, staple or tear mark","placeholder":"e.g. Folded twice with staple mark at top-left","question":"What fold, stamp, crease or physical mark is on the document or folder?","decoys":["Creased down the middle","Staple holes at the top-left corner","Slight ink smudge near bottom margin","Dog-eared bottom-right corner","Faint coffee ring on back page","Blue office stamp on the cover"]},
        {"label":"3. Accompanying card, slip or item","placeholder":"e.g. Passport photo clipped inside","question":"Which secondary card, photo or slip was kept together with the document?","decoys":["Two passport-size photographs","Yellow sticky note with phone number","Bank deposit slip","Photocopy of college ID","Aadhaar acknowledgement slip","Paper clip with small receipt"]},
        {"label":"4. Additional unique identity (name, last 4 digits or issuer)","placeholder":"e.g. last 4 digits, issuing office or middle name","question":"Describe one additional private detail on the document (such as middle name, issuing city or last 4 digits).","decoys":[]}
    ],
    "Bag":[
        {"label":"1. Inner lining or compartment detail","placeholder":"e.g. Grey nylon lining with torn mesh pocket","question":"What is the inner lining colour or distinctive compartment detail inside the bag?","decoys":["Grey nylon inner lining","Orange padded laptop sleeve","Torn inner mesh pocket","Blue waterproof inner fabric","Checkered front organizer pocket","Black lining with pen stain"]},
        {"label":"2. External mark, patch or zipper flaw","placeholder":"e.g. Broken zipper pull on front pocket","question":"Where is the external mark, broken zipper, patch or wear on your bag?","decoys":["Missing zipper pull on front pocket","Frayed strap on the left shoulder","Small paint spot near the base","Keyring carabiner clipped to top loop","Scuffed bottom corner","Stitched college badge on flap"]},
        {"label":"3. Key item kept inside a pocket","placeholder":"e.g. Blue steel bottle and spiral notebook","question":"Which specific personal item was kept inside one of the bag's pockets?","decoys":["Blue steel water bottle","Black spiral notebook","Red umbrella in side pouch","Silver pencil pouch","Glasses case in top zip pocket","Power bank in front compartment"]},
        {"label":"4. Additional unique identity (tag, keychain or brand detail)","placeholder":"e.g. luggage tag name, ribbon tied to handle or badge","question":"Describe one additional unique tag, keychain, or detail inside/on your bag not listed above.","decoys":[]}
    ],
    "Keys":[
        {"label":"1. Keychain / fob material or design","placeholder":"e.g. Brown leather strap with brass ring","question":"What keychain, lanyard or fob is attached to the keys?","decoys":["Brown leather loop keychain","Blue fabric lanyard","Metal bottle-opener keyring","Rubber cartoon charm","Black braided paracord tag","Plain silver split ring"]},
        {"label":"2. Key count, shape or physical mark","placeholder":"e.g. 3 keys including one black plastic-head key","question":"How many keys are on the ring and what distinctive mark or key type is present?","decoys":["Two brass keys and one silver bike key","Three keys with one red-capped key","Four flat keys with a small padlock key","Single car flip-key with worn button","Two dimple keys with engraved number","One bent key tip on a copper key"]},
        {"label":"3. Tag, label or charm attached","placeholder":"e.g. Small white plastic tag marked B-204","question":"What tag, charm, mini tool or label is attached alongside the keys?","decoys":["White plastic label tag","Tiny silver whistle","Mini LED flashlight","Numbered locker token","Small brass bell charm","Red rubber key cap"]},
        {"label":"4. Additional unique identity (brand, code or engraving)","placeholder":"e.g. Godrej/Honda logo, room code or engraved initials","question":"Describe one additional unique engraving, brand, or code on your keys or keychain.","decoys":[]}
    ],
    "Other":[
        {"label":"1. Inside / underside pattern or finish","placeholder":"e.g. Matte black interior with white label","question":"What is the inner, underside or hidden pattern/finish of your item?","decoys":["Plain matte finish underneath","White stitched size/care label","Velvet-lined inner surface","Brushed metal underside","Checkered fabric inside","Smooth glossy finish"]},
        {"label":"2. External physical mark or wear","placeholder":"e.g. Small dent or sticker on left edge","question":"Where is the small external scratch, dent, stain or physical mark on your item?","decoys":["Small scratch on the left edge","Faint ink mark near the clasp","Slightly bent corner","Chipped coating on the handle","Worn-out logo on the front","Tiny sticker residue on the back"]},
        {"label":"3. Enclosed or attached accessory","placeholder":"e.g. Blue ribbon or pouch kept with it","question":"Which personal item, cover or accessory was enclosed with or attached to it?","decoys":["Black cloth storage pouch","Blue wrist strap","Small name tag","Protective plastic sleeve","Spare button or clip","Folded paper note"]},
        {"label":"4. Additional unique identity (not covered above)","placeholder":"e.g. initials, serial hint or custom engraving","question":"Describe one additional unique detail, engraving or mark on your item not listed above.","decoys":[]}
    ]
}
def get_coords(loc):
    raw=str(loc or "").strip()
    if not raw:return None
    n=norm(raw)
    if n in GEO_PLACES:return GEO_PLACES[n]
    for name,xy in LANDMARKS.items():
        if name.lower()==raw.lower() or norm(name.split(",")[0]) in n:return xy
    for key in sorted(GEO_PLACES,key=len,reverse=True):
        if key!="ahmedabad" and key in n:return GEO_PLACES[key]
    if "ahmedabad" in n:return GEO_PLACES["ahmedabad"]
    if n in _GEO_CACHE:return _GEO_CACHE[n]
    try:
        geo=Nominatim(user_agent="findback-civic-recovery",timeout=2)
        res=geo.geocode(raw,exactly_one=True)
        xy=(round(res.latitude,6),round(res.longitude,6)) if res else None
    except Exception:
        xy=None
    _GEO_CACHE[n]=xy
    return xy
def img_features(path):
    im=cv2.imread(path)
    if im is None:return None
    h,w=im.shape[:2]
    gray=cv2.cvtColor(cv2.resize(im,(9,8)),cv2.COLOR_BGR2GRAY)
    dh=(gray[:,1:]>gray[:,:-1]).flatten().astype(np.uint8)
    agray=cv2.cvtColor(cv2.resize(im,(8,8)),cv2.COLOR_BGR2GRAY)
    ah=(agray>agray.mean()).flatten().astype(np.uint8)
    cy0,cy1=int(h*0.18),max(int(h*0.82),int(h*0.18)+2)
    cx0,cx1=int(w*0.18),max(int(w*0.82),int(w*0.18)+2)
    crop=im[cy0:cy1,cx0:cx1]
    cgray=cv2.cvtColor(cv2.resize(crop,(9,8)),cv2.COLOR_BGR2GRAY)
    cdh=(cgray[:,1:]>cgray[:,:-1]).flatten().astype(np.uint8)
    hist=cv2.calcHist([cv2.resize(im,(64,64))],[0,1,2],None,[4,4,4],[0,256,0,256,0,256])
    hist=cv2.normalize(hist,None,1.0,0.0,cv2.NORM_L1).flatten()
    hsv=cv2.cvtColor(cv2.resize(crop,(64,64)),cv2.COLOR_BGR2HSV)
    hsv_hist=cv2.calcHist([hsv],[0,1,2],None,[8,4,4],[0,180,0,256,0,256])
    hsv_hist=cv2.normalize(hsv_hist,None,1.0,0.0,cv2.NORM_L1).flatten()
    thumb=cv2.cvtColor(cv2.resize(crop,(8,8)),cv2.COLOR_BGR2GRAY).astype(np.float32).flatten()
    thumb=thumb-thumb.mean()
    tnorm=float(np.linalg.norm(thumb))
    if tnorm>1e-6:thumb=thumb/tnorm
    scale=min(1.0,480.0/max(h,w))
    ogray=cv2.cvtColor(cv2.resize(im,(max(32,int(w*scale)),max(32,int(h*scale)))),cv2.COLOR_BGR2GRAY)
    orb=cv2.ORB_create(nfeatures=400)
    _,des=orb.detectAndCompute(ogray,None)
    out={"dhash":"".join(map(str,dh.tolist())),"center_dhash":"".join(map(str,cdh.tolist())),
         "ahash":"".join(map(str,ah.tolist())),"hist":hist.tolist(),"hsv_hist":hsv_hist.tolist(),
         "thumb":np.round(thumb,4).tolist()}
    if des is not None and len(des)>=2:
        out["orb"]=base64.b64encode(des.astype(np.uint8).tobytes()).decode()
        out["orb_rows"]=int(des.shape[0])
    return out
def _hash_sim(ha,hb):
    if not ha or not hb or len(ha)!=len(hb):return None
    ham=sum(x!=y for x,y in zip(ha,hb))
    return max(0.0,min(1.0,1.0-ham/40.0))
def _hist_sim(ha,hb):
    if not ha or not hb or len(ha)!=len(hb):return None
    va=np.array(ha,dtype=np.float32); vb=np.array(hb,dtype=np.float32)
    sa=float(va.sum()); sb=float(vb.sum())
    if sa<=0 or sb<=0:return 0.0
    va_l1=va/sa; vb_l1=vb/sb
    inter=float(np.minimum(va_l1,vb_l1).sum())
    cos=float(np.dot(va,vb)/(np.linalg.norm(va)*np.linalg.norm(vb)+1e-9))
    bhatt=float(np.sqrt(np.maximum(0.0,va_l1*vb_l1)).sum())
    return max(0.0,min(1.0,0.4*inter+0.3*cos+0.3*bhatt))
def _orb_sim(fa,fb):
    if not fa.get("orb") or not fb.get("orb"):return None
    try:
        ra=int(fa.get("orb_rows",0)); rb=int(fb.get("orb_rows",0))
        if ra<2 or rb<2:return None
        da=np.frombuffer(base64.b64decode(fa["orb"]),dtype=np.uint8).reshape(ra,32)
        db=np.frombuffer(base64.b64decode(fb["orb"]),dtype=np.uint8).reshape(rb,32)
        bf=cv2.BFMatcher(cv2.NORM_HAMMING)
        ms=bf.knnMatch(da,db,k=2)
        good=[m for pair in ms if len(pair)==2 for m,n in [pair] if m.distance<0.78*n.distance]
        denom=max(12.0,0.06*min(ra,rb))
        return max(0.0,min(1.0,len(good)/denom))
    except Exception:
        return None
def image_score(a,b):
    if not a or not b:return None
    try:
        fa=json.loads(a); fb=json.loads(b)
        parts=[]
        hsv_s=_hist_sim(fa.get("hsv_hist"),fb.get("hsv_hist"))
        bgr_s=_hist_sim(fa.get("hist"),fb.get("hist"))
        if hsv_s is not None:parts.append((hsv_s,0.35))
        elif bgr_s is not None:parts.append((bgr_s,0.35))
        hs=[x for x in (_hash_sim(fa.get("dhash"),fb.get("dhash")),
                        _hash_sim(fa.get("center_dhash"),fb.get("center_dhash")),
                        _hash_sim(fa.get("ahash"),fb.get("ahash"))) if x is not None]
        if hs:parts.append((max(hs)*0.6+sum(hs)/len(hs)*0.4,0.30))
        orb_s=_orb_sim(fa,fb)
        if orb_s is not None:parts.append((orb_s,0.25))
        if fa.get("thumb") and fb.get("thumb") and len(fa["thumb"])==len(fb["thumb"]):
            ta=np.array(fa["thumb"],dtype=np.float32); tb=np.array(fb["thumb"],dtype=np.float32)
            tsim=max(0.0,float(np.dot(ta,tb)/(np.linalg.norm(ta)*np.linalg.norm(tb)+1e-9)))
            parts.append((tsim,0.10))
        if not parts:return 0.0
        wsum=sum(w for _,w in parts)
        return round(100.0*sum(v*w for v,w in parts)/wsum,2)
    except Exception:return 0.0
_STOP={"a","an","the","and","or","in","on","at","with","for","of","to","is","was","are","near","by","from","its","my","it","this","that","found","lost","item","color","colour","coloured","colored","model","models","brand","type","plain","exterior"}
_SYN_GROUPS=[
    {"mobile","phone","smartphone","cellphone","handset","telephone"},
    {"wallet","purse","billfold","cardholder","clutch"},
    {"bag","backpack","rucksack","satchel","handbag","tote","duffel","luggage","bagpack"},
    {"earphone","earbud","airpod","headphone","headset","neckband"},
    {"glass","spectacle","sunglass","eyewear","goggle","spec"},
    {"key","keychain","keyring","fob"},
    {"laptop","notebook","macbook","chromebook","ultrabook"},
    {"watch","smartwatch","wristwatch"},
    {"charger","adapter","cable","powerbank"},
    {"document","card","id","aadhar","aadhaar","pan","passport","license","licence","certificate"},
    {"grey","gray"},
]
_SYN_MAP={}
for idx,grp in enumerate(_SYN_GROUPS):
    canon=f"syn{idx}"
    for tok in grp:_SYN_MAP[tok]=canon
def _stem_token(t):
    if len(t)>4 and t.endswith("ies"):t=t[:-3]+"y"
    elif len(t)>4 and t.endswith("es") and not t.endswith("ses"):t=t[:-2]
    elif len(t)>3 and t.endswith("s") and not t.endswith("ss"):t=t[:-1]
    elif len(t)>5 and t.endswith("ed"):t=t[:-2]
    elif len(t)>6 and t.endswith("ing"):t=t[:-3]
    return t
def _canon_tokens(text):
    out=[]
    for raw in norm(text).split():
        st=_stem_token(raw)
        if st in _STOP or raw in _STOP:continue
        out.append(_SYN_MAP.get(st,_SYN_MAP.get(raw,st)))
    return out
def text_score(a,b):
    try:
        ta_tokens=_canon_tokens(f'{a.get("item_name","")} {a.get("description","")}')
        tb_tokens=_canon_tokens(f'{b.get("item_name","")} {b.get("description","")}')
        na_tokens=_canon_tokens(a.get("item_name",""))
        nb_tokens=_canon_tokens(b.get("item_name",""))
        ca=norm(a.get("category","")); cb=norm(b.get("category",""))
        same_cat=bool(ca and cb and ca==cb)
        diff_cat=bool(ca and cb and ca!=cb and "other" not in (ca,cb))
        doc_a=" ".join(na_tokens*2+ta_tokens+([ca] if ca else []))
        doc_b=" ".join(nb_tokens*2+tb_tokens+([cb] if cb else []))
        word_cos=0.0
        if doc_a.strip() and doc_b.strip():
            mat=TfidfVectorizer(use_idf=False,sublinear_tf=True,ngram_range=(1,2),token_pattern=r"(?u)\b\w+\b").fit_transform([doc_a,doc_b])
            word_cos=float(cosine_similarity(mat)[0,1])
        raw_a=norm(f'{a.get("item_name","")} {a.get("description","")}')
        raw_b=norm(f'{b.get("item_name","")} {b.get("description","")}')
        char_cos=0.0
        if raw_a and raw_b:
            cmat=TfidfVectorizer(analyzer="char_wb",ngram_range=(3,5),use_idf=False).fit_transform([raw_a,raw_b])
            char_cos=float(cosine_similarity(cmat)[0,1])
        sa=set(ta_tokens); sb=set(tb_tokens)
        overlap=(len(sa&sb)/min(len(sa),len(sb))) if (sa and sb) else 0.0
        jaccard=(len(sa&sb)/len(sa|sb)) if (sa and sb) else 0.0
        name_seq=SequenceMatcher(None," ".join(sorted(na_tokens))," ".join(sorted(nb_tokens))).ratio() if (na_tokens or nb_tokens) else 0.0
        score=0.45*word_cos+0.20*char_cos+0.20*(0.6*overlap+0.4*jaccard)+0.15*name_seq
        if same_cat and (sa&sb):score=min(1.0,score+0.12)
        elif diff_cat:score*=0.55
        return round(min(100.0,max(0.0,score*100.0)),2)
    except Exception:return 0.0
def location_score(a,b):
    ca=(a.get("latitude"),a.get("longitude"))
    cb=(b.get("latitude"),b.get("longitude"))
    if not all(x is not None for x in ca):ca=get_coords(a.get("location")) or (None,None)
    if not all(x is not None for x in cb):cb=get_coords(b.get("location")) or (None,None)
    if all(x is not None for x in ca+cb):
        d=round(geodesic(ca,cb).km,2)
        return round(100.0*math.exp(-d/10.0),2),d
    na=norm(a.get("location","")); nb=norm(b.get("location",""))
    if na and na==nb:return 100.0,None
    if na and nb and (na in nb or nb in na):return 82.0,None
    aa=set(na.split())-{"near","road","ahmedabad"}; bb=set(nb.split())-{"near","road","ahmedabad"}
    if not aa or not bb:
        aa=set(na.split()); bb=set(nb.split())
    seq=SequenceMatcher(None,na,nb).ratio() if (na and nb) else 0.0
    jacc=len(aa&bb)/max(1,len(aa|bb))
    return round(min(85.0,max(jacc*80.0,seq*65.0)),2),None
def score_pair(lost,found):
    im=image_score(lost.get("features"),found.get("features"))
    tx=text_score(lost,found); loc,dist=location_score(lost,found)
    weights={"image":.5,"text":.3,"location":.2} if im is not None else {"image":0,"text":.6,"location":.4}
    total=round((im or 0)*weights["image"]+tx*weights["text"]+loc*weights["location"],2)
    return im,tx,loc,dist,total,weights
def image_id_for(item_id):
    r=query("SELECT image_id FROM item_images WHERE item_id=%s ORDER BY image_id LIMIT 1",(item_id,),True)
    return r["image_id"] if r else None
def item_public(item):
    return {"item_id":item["item_id"],"tracking_id":item["tracking_id"],"type":item["type"],"item_name":item["item_name"],
            "category":item["category"],"description":item["description"],"location":item["location"],"status":item["status"],
            "created_at":str(item["created_at"]),"image_id":item.get("image_id"),"match_count":item.get("match_count",0)}
def image_for(item_id):
    r=query("SELECT file_path FROM item_images WHERE item_id=%s ORDER BY image_id LIMIT 1",(item_id,),True)
    return r["file_path"] if r else None
def match_records(uid=None,admin=False):
    rows=query("""SELECT m.*,l.item_name lost_name,l.tracking_id lost_tracking,l.location lost_location,l.description lost_description,
      l.status lost_status,l.user_id owner_id,f.item_name found_name,f.tracking_id found_tracking,f.location found_location,f.description found_description,
      f.status found_status,f.user_id finder_id,lo.name owner_name,fi.name finder_name,v.status verification_status,v.attempt_count
      FROM ai_matches m JOIN items l ON l.item_id=m.lost_item_id JOIN items f ON f.item_id=m.found_item_id
      JOIN users lo ON lo.user_id=l.user_id JOIN users fi ON fi.user_id=f.user_id
      LEFT JOIN verifications v ON v.match_id=m.match_id
      ORDER BY m.total_score DESC""")
    out=[]
    for x in rows:
        role="owner" if uid==x["owner_id"] else "finder" if uid==x["finder_id"] else "admin"
        if not admin and uid not in (x["owner_id"],x["finder_id"]):continue
        unlocked=x["status"] in ("verified","recovered") or x["verification_status"]=="admin_cleared"
        can_retry_pending=(x["verification_status"]=="pending" and (x["attempt_count"] or 0)==0)
        can_verify=role=="owner" and x["status"]=="potential" and x["lost_status"]=="active" and x["found_status"]=="active" and (x["verification_status"] is None or can_retry_pending)
        owner_label=x["owner_name"] if (admin or unlocked or role=="owner") else "Owner"
        finder_label=x["finder_name"] if (admin or unlocked or role=="finder") else "Finder"
        out.append({"match_id":x["match_id"],"role":role,"status":x["status"],"chat_unlocked":bool(unlocked),
          "can_verify":bool(can_verify),
          "owner_label":owner_label,"finder_label":finder_label,
          "lost":{"name":x["lost_name"],"tracking_id":x["lost_tracking"],"location":x["lost_location"],"description":x["lost_description"],"image_id":image_id_for(x["lost_item_id"])},
          "found":{"name":x["found_name"],"tracking_id":x["found_tracking"],"location":x["found_location"],"description":x["found_description"],"image_id":image_id_for(x["found_item_id"])},
          "scores":{"image":float(x["image_score"]) if x["image_score"] is not None else None,"text":float(x["text_score"]),"location":float(x["location_score"]),"total":float(x["total_score"])},
          "weights":{"image":.5 if x["image_score"] is not None else 0,"text":.3 if x["image_score"] is not None else .6,"location":.2 if x["image_score"] is not None else .4},
          "distance_km":float(x["distance_km"]) if x["distance_km"] is not None else None,
          "verification":{"status":x["verification_status"],"attempts_remaining":1 if (x["verification_status"] is None or can_retry_pending) else 0}})
    return out
def json_body():return request.get_json(silent=True) or {}
@app.route("/")
def home():return render_template("index.html")
@app.route("/api",methods=["GET","POST"])
def api():
    if not csrf():return fail("Security token missing or expired. Please refresh the page.",403)
    route=request.args.get("r","").strip("/")
    b=json_body()
    try:
        if route=="auth/me":
            u=current_user(); return jsonify(ok=True,user=({"id":u["user_id"],"name":u["name"],"email":u["email"],"role":u["role"],"trust_points":u["trust_points"],"upi_id":u.get("upi_id"),"masked_id":f"FB-USR-{900+u['user_id']}"} if u else None),csrf=session.setdefault("csrf",secrets.token_hex(32)))
        if route=="auth/register" and request.method=="POST":
            name=(b.get("name") or "").strip(); email=(b.get("email") or "").strip().lower(); pw=b.get("password") or ""; role=b.get("role","owner")
            if len(name)<2 or len(pw)<8 or role not in ("owner","finder") or "@" not in email:return fail("Enter valid details. Password must contain at least 8 characters.")
            if query("SELECT user_id FROM users WHERE email=%s",(email,),True):return fail("An account with this email already exists.",409)
            execute("INSERT INTO users(name,email,phone,password_hash,role,status,created_at) VALUES(%s,%s,%s,%s,%s,'active',%s)",(name,email,b.get("phone"),__import__("bcrypt").hashpw(pw.encode(),__import__("bcrypt").gensalt()).decode(),role,now()))
            return jsonify(ok=True,message="Account created. Please log in.")
        if route=="auth/login" and request.method=="POST":
            email=(b.get("email") or "").lower(); u=query("SELECT * FROM users WHERE email=%s",(email,),True)
            import bcrypt
            if not u or not bcrypt.checkpw((b.get("password") or "").encode(),u["password_hash"].encode()):return fail("Email or password is incorrect.",401)
            if u["status"]!="active":return fail("This account is suspended.",403)
            if b.get("as_admin") and u["role"]!="admin":return fail("Administrator access required.",403)
            session.clear(); session["uid"]=u["user_id"]; session["csrf"]=secrets.token_hex(32)
            audit(u["user_id"],"LOGIN","User signed in.","success")
            return jsonify(ok=True,user={"id":u["user_id"],"name":u["name"],"email":u["email"],"role":u["role"],"trust_points":u["trust_points"],"upi_id":u.get("upi_id"),"masked_id":f"FB-USR-{900+u['user_id']}"},csrf=session["csrf"])
        if route=="auth/logout" and request.method=="POST":
            session.clear(); session["csrf"]=secrets.token_hex(32); return jsonify(ok=True,csrf=session["csrf"])
        if route=="auth/forgot" and request.method=="POST":
            email=(b.get("email") or "").strip().lower()
            u=query("SELECT user_id,name,email FROM users WHERE email=%s",(email,),True)
            if not u:return fail("No account was found for that email address.",404)
            import bcrypt
            otp=f"{secrets.randbelow(1000000):06d}"
            rid,_=execute("INSERT INTO password_resets(user_id,otp_hash,expires_at,used,attempts,created_at) VALUES(%s,%s,%s,0,0,%s)",
                    (u["user_id"],bcrypt.hashpw(otp.encode(),bcrypt.gensalt()).decode(),(datetime.now()+timedelta(minutes=10)).strftime("%Y-%m-%d %H:%M:%S"),now()))
            mode,err=send_reset_email(u["email"],u["name"],otp)
            if mode=="error":
                execute("DELETE FROM password_resets WHERE reset_id=%s",(rid,))
                audit(u["user_id"],"PASSWORD_RESET_EMAIL_FAILED",f"SMTP failed: {err}","warning")
                return fail(f"Could not send reset email ({err}). Please check SMTP settings in .env.",500)
            audit(u["user_id"],"PASSWORD_RESET_REQUEST",f"Password reset code generated ({mode}).","info")
            if mode=="sent":
                return jsonify(ok=True,message="A six-digit reset code has been sent to your email address. It expires in 10 minutes.")
            return jsonify(ok=True,message="SMTP is not configured (local mode). A six-digit reset code was generated and expires in 10 minutes.",dev_otp=otp)
        if route=="auth/reset" and request.method=="POST":
            email=(b.get("email") or "").strip().lower(); otp=str(b.get("otp") or "").strip(); pw=b.get("password") or ""
            if len(pw)<8:return fail("New password must contain at least 8 characters.")
            u=query("SELECT user_id FROM users WHERE email=%s",(email,),True)
            if not u:return fail("Invalid reset request.",400)
            reset=query("SELECT * FROM password_resets WHERE user_id=%s AND used=0 ORDER BY reset_id DESC LIMIT 1",(u["user_id"],),True)
            if not reset or reset["attempts"]>=5 or reset["expires_at"]<datetime.now():return fail("Reset code expired or unavailable.",400)
            import bcrypt
            if not bcrypt.checkpw(otp.encode(),reset["otp_hash"].encode()):
                execute("UPDATE password_resets SET attempts=attempts+1 WHERE reset_id=%s",(reset["reset_id"],))
                return fail("The reset code is incorrect.")
            execute("UPDATE users SET password_hash=%s WHERE user_id=%s",(bcrypt.hashpw(pw.encode(),bcrypt.gensalt()).decode(),u["user_id"]))
            execute("UPDATE password_resets SET used=1 WHERE reset_id=%s",(reset["reset_id"],))
            audit(u["user_id"],"PASSWORD_RESET","Password was reset successfully.","success")
            return jsonify(ok=True,message="Password reset successfully. Please log in.")
        if route=="meta":
            clues_meta={cat:[{"label":c["label"],"placeholder":c["placeholder"],"question":c["question"]} for c in items] for cat,items in CATEGORY_CLUES.items()}
            return jsonify(ok=True,categories=CATEGORIES,landmarks=list(LANDMARKS),meetups=MEETUPS,category_clues=clues_meta)
        if route=="public/feed":
            items=query("""SELECT i.*, (SELECT image_id FROM item_images im WHERE im.item_id=i.item_id LIMIT 1) image_id
              FROM items i WHERE i.type='found' AND i.status IN ('active','matched') ORDER BY i.created_at DESC LIMIT 12""")
            return jsonify(ok=True,items=[{"item_name":x["item_name"],"location":x["location"],"tracking_id":x["tracking_id"],"image_id":x["image_id"]} for x in items])
        if route=="image":
            iid=request.args.get("id",type=int); im=query("SELECT file_path FROM item_images WHERE image_id=%s",(iid,),True)
            if not im:return fail("Image not found.",404)
            return send_from_directory(UPLOAD_DIR,im["file_path"])
        if route=="notifications":
            u,e=logged()
            if e:return e
            rows=query("SELECT notification_id,match_id,title,message,link_view,is_read,created_at FROM notifications WHERE user_id=%s ORDER BY notification_id DESC LIMIT 25",(u["user_id"],))
            unread=sum(1 for x in rows if not x["is_read"])
            return jsonify(ok=True,unread=unread,notifications=[{**x,"is_read":bool(x["is_read"]),"created_at":str(x["created_at"])} for x in rows])
        if route=="notifications/read" and request.method=="POST":
            u,e=logged()
            if e:return e
            if b.get("all"):
                execute("UPDATE notifications SET is_read=1 WHERE user_id=%s",(u["user_id"],))
            elif b.get("notification_id"):
                execute("UPDATE notifications SET is_read=1 WHERE notification_id=%s AND user_id=%s",(int(b.get("notification_id",0)),u["user_id"]))
            return jsonify(ok=True)
        if route in ("items/lost","items/found") and request.method=="POST":
            u,e=logged()
            if e:return e
            if u["role"]=="admin":return fail("Administrators cannot submit member reports.",403)
            typ="lost" if route.endswith("lost") else "found"
            data=request.form; name=data.get("item_name","").strip(); desc=data.get("description","").strip(); loc=data.get("location","").strip()
            cat=data.get("category","Other")
            if cat not in CATEGORIES:cat="Other"
            if not name or not desc or not loc:return fail("Item name, description and location are required.")
            dt=data.get("event_at") or None
            if dt:
                try:dt=datetime.strptime(dt,"%Y-%m-%dT%H:%M").strftime("%Y-%m-%d %H:%M:%S")
                except:return fail("Date/time is invalid.")
            latlon=get_coords(loc); lat,lon=latlon if latlon else (None,None)
            clues=[]
            if typ=="lost":
                for i in range(1,5):
                    clue=data.get(f"clue{i}","").strip()
                    if len(clue)<4:return fail("All four private ownership clues are required.")
                    clues.append(clue)
                if len(set(norm(x) for x in clues))<4:return fail("Each private clue must be different.")
            tid=f"FB-{datetime.now().year}-{secrets.randbelow(9000)+1000}"
            iid,_=execute("INSERT INTO items(tracking_id,user_id,type,item_name,category,description,event_at,location,latitude,longitude,status,created_at) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'active',%s)",
                (tid,u["user_id"],typ,name,cat,desc,dt,loc,lat,lon,now()))
            if typ=="lost":
                cat_qs=CATEGORY_CLUES.get(cat,CATEGORY_CLUES["Other"])
                for i,c in enumerate(clues,1):
                    q_text=cat_qs[i-1]["question"]
                    execute("INSERT INTO item_private_clues(item_id,slot,clue_type,question,answer_cipher,answer_hmac,created_at) VALUES(%s,%s,%s,%s,%s,%s,%s)",
                       (iid,i,"mcq" if i<4 else "text",q_text,encrypt_clue(c),clue_hmac(c),now()))
            file=request.files.get("photo")
            if file and file.filename:
                if len(file.read())>5*1024*1024:return fail("Image must be smaller than 5 MB.")
                file.stream.seek(0)
                try:
                    im=ImageOps.exif_transpose(Image.open(file.stream)).convert("RGB"); im.thumbnail((1200,1200)); fname=uuid.uuid4().hex+".jpg"; path=os.path.join(UPLOAD_DIR,fname); im.save(path,"JPEG",quality=85)
                except:return fail("Only valid JPEG, PNG, GIF or WebP images are allowed.")
                feat=json.dumps(img_features(path))
                execute("INSERT INTO item_images(item_id,file_path,mime_type,features,created_at) VALUES(%s,%s,'image/jpeg',%s,%s)",(iid,fname,feat,now()))
            audit(u["user_id"],typ.upper()+"_REPORT",f"{typ.title()} report submitted. Tracking ID {tid}.","success")
            matches=run_matching(iid,typ)
            return jsonify(ok=True,tracking_id=tid,matches_found=matches)
        if route=="dashboard":
            u,e=logged()
            if e:return e
            items=query("SELECT i.*,(SELECT image_id FROM item_images im WHERE im.item_id=i.item_id LIMIT 1) image_id,(SELECT COUNT(*) FROM ai_matches m WHERE m.lost_item_id=i.item_id OR m.found_item_id=i.item_id) match_count FROM items i WHERE user_id=%s ORDER BY created_at DESC",(u["user_id"],))
            kpi={"lost":sum(x["type"]=="lost" for x in items),"found":sum(x["type"]=="found" for x in items),"trust_points":u["trust_points"],"recovered":sum(x["status"]=="recovered" for x in items)}
            return jsonify(ok=True,kpi=kpi,items=[item_public(x) for x in items],matches=match_records(u["user_id"]),cashback=cashback_summary_for(u) if u["role"] in ("finder","owner") else None)
        if route=="cashback/summary":
            u,e=logged()
            if e:return e
            return jsonify(ok=True,cashback=cashback_summary_for(u))
        if route=="cashback/upi" and request.method=="POST":
            u,e=logged()
            if e:return e
            upi=(b.get("upi_id") or "").strip()
            if not valid_upi(upi):return fail("Enter a valid UPI ID (e.g. name@okicici).")
            execute("UPDATE users SET upi_id=%s WHERE user_id=%s",(upi,u["user_id"]))
            return jsonify(ok=True,upi_id=upi,message="UPI ID saved.")
        if route=="cashback/claim" and request.method=="POST":
            u,e=logged()
            if e:return e
            if u["role"]=="admin":return fail("Administrators cannot claim cashback.",403)
            upi=(b.get("upi_id") or u.get("upi_id") or "").strip()
            if not valid_upi(upi):return fail("Enter a valid UPI ID (e.g. name@okicici).")
            try:pts=int(b.get("points",0))
            except Exception:return fail("Enter a valid number of points.")
            summary=cashback_summary_for(u)
            avail=summary["available_points"]
            if avail<50:return fail("Minimum 50 available trust points required to claim cashback.")
            if pts<50 or pts>avail:return fail(f"Points to redeem must be between 50 and {avail}.")
            elig=summary["eligible_matches"]
            if not elig:return fail("Complete at least one verified handover with an owner before requesting cashback.")
            req_mid=b.get("match_id")
            target_m=next((x for x in elig if str(x["match_id"])==str(req_mid)),elig[0]) if req_mid else elig[0]
            tier_info=cashback_tier(avail)
            amount=round(pts*tier_info["rate"],2)
            _,rc=execute("UPDATE users SET trust_points=trust_points-%s,upi_id=%s WHERE user_id=%s AND trust_points>=%s",(pts,upi,u["user_id"],pts))
            if not rc:return fail("Insufficient trust points.")
            rid,_=execute("INSERT INTO cashback_rewards(user_id,owner_id,match_id,points_used,rate_per_pt,tier_name,amount_inr,upi_id,status,created_at) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,'pending',%s)",
                (u["user_id"],target_m["owner_id"],target_m["match_id"],pts,tier_info["rate"],tier_info["tier"],amount,upi,now()))
            audit(u["user_id"],"CASHBACK_CLAIMED",f"Finder requested ₹{amount:.2f} cashback ({pts} pts, {tier_info['tier']} @ ₹{tier_info['rate']:.2f}/pt) from owner {target_m['owner_name']} ({target_m['lost_tracking']}) to {upi}.","info")
            notify(target_m["owner_id"],"Cashback payment requested",f"{u['name']} requested ₹{amount:.2f} cashback ({pts} pts, {tier_info['tier']}) for {target_m['lost_tracking']}. Pay via UPI QR on your Dashboard.","dashboard",target_m["match_id"])
            u_fresh=current_user() or u
            return jsonify(ok=True,reward_id=rid,amount_inr=amount,message=f"Cashback request for ₹{amount:.2f} sent to {target_m['owner_name']} for UPI payment.",cashback=cashback_summary_for(u_fresh))
        if route=="cashback/owner_pay" and request.method=="POST":
            u,e=logged()
            if e:return e
            rid=int(b.get("reward_id",0)); decision=b.get("decision","paid"); utr=(b.get("utr_ref") or "").strip(); notes=(b.get("notes") or "").strip()
            if decision not in ("paid","rejected"):return fail("Invalid decision.")
            cb=query("SELECT * FROM cashback_rewards WHERE reward_id=%s AND owner_id=%s",(rid,u["user_id"]),True)
            if not cb or cb["status"]!="pending":return fail("Cashback request not found or already processed.",404)
            if decision=="paid" and not valid_utr(utr):return fail("Enter a valid 6–32 character UPI UTR / transaction reference.")
            if decision=="rejected" and not notes:return fail("Reason notes are required when declining a request.")
            ts=now() if decision=="paid" else None
            execute("UPDATE cashback_rewards SET status=%s,utr_ref=%s,notes=%s,paid_at=%s WHERE reward_id=%s",
                    (decision,utr or None,notes or None,ts,rid))
            if decision=="rejected":
                execute("UPDATE users SET trust_points=trust_points+%s WHERE user_id=%s",(cb["points_used"],cb["user_id"]))
            audit(u["user_id"],"CASHBACK_PAID_BY_OWNER" if decision=="paid" else "CASHBACK_DECLINED_BY_OWNER",
                  f"Owner {u['name']} marked cashback #{rid} (₹{float(cb['amount_inr']):.2f}, {cb['points_used']} pts) as {decision}"+(f" UTR {utr}" if utr else "")+(f": {notes}" if notes else ""),"success" if decision=="paid" else "warning")
            notify(cb["user_id"],"Cashback paid by Owner via UPI" if decision=="paid" else "Cashback request declined",
                   f"{u['name']} paid your ₹{float(cb['amount_inr']):.2f} cashback ({cb['points_used']} pts) to {cb['upi_id']} (UTR: {utr})." if decision=="paid" else f"{u['name']} declined your ₹{float(cb['amount_inr']):.2f} cashback request: {notes}. Points returned to your balance.",
                   "dashboard",cb["match_id"])
            return jsonify(ok=True,message=("Cashback marked as paid via UPI." if decision=="paid" else "Cashback request declined."))
        if route=="matches":
            u,e=logged()
            if e:return e
            return jsonify(ok=True,matches=match_records(u["user_id"]))
        if route=="verify/start" and request.method=="POST":
            u,e=logged()
            if e:return e
            mid=int(b.get("match_id",0)); m=query("SELECT m.*,l.user_id owner_id,l.category lost_category,l.status lost_status,f.status found_status FROM ai_matches m JOIN items l ON l.item_id=m.lost_item_id JOIN items f ON f.item_id=m.found_item_id WHERE m.match_id=%s",(mid,),True)
            if not m or m["owner_id"]!=u["user_id"]:return fail("Only the owner can verify this match.",403)
            if m["status"]!="potential" or m["lost_status"]!="active" or m["found_status"]!="active":return fail("This claim is locked or no longer available.",403,locked=True)
            v=query("SELECT * FROM verifications WHERE match_id=%s",(mid,),True)
            if v:
                if v["status"]=="pending" and (v["attempt_count"] or 0)==0:
                    ch=json.loads(v["challenge_json"])
                    return jsonify(ok=True,challenge={"mcq":ch["mcq"],"text":ch["text"]})
                return fail("Verification has already been attempted.",403,locked=True)
            clues=query("SELECT * FROM item_private_clues WHERE item_id=%s ORDER BY slot",(m["lost_item_id"],))
            if len(clues)<4:return fail("Private ownership clues are missing.",500)
            real=[decrypt_clue(c["answer_cipher"]) for c in clues]
            cat_clues=CATEGORY_CLUES.get(m["lost_category"],CATEGORY_CLUES["Other"])
            fallback_decoys=["Plain inner lining","Small surface mark","Personal tag inside","Black outer finish","Standard clasp","Neutral strap"]
            mcq=[]; answer_idx=[]
            for i in range(3):
                pool_opts=[real[i]]+cat_clues[i]["decoys"]+fallback_decoys
                pool_opts=list(dict.fromkeys(pool_opts))
                decoys=[x for x in pool_opts if norm(x)!=norm(real[i])]
                selected=[real[i]]+decoys[:3]; secrets.SystemRandom().shuffle(selected)
                mcq.append({"q":clues[i]["question"],"options":selected}); answer_idx.append(selected.index(real[i]))
            challenge={"mcq":mcq,"text":{"q":clues[3]["question"]},"answers":answer_idx,"text_answer":real[3]}
            execute("INSERT INTO verifications(match_id,claimant_id,attempt_count,max_attempts,status,challenge_json,started_at) VALUES(%s,%s,0,1,'pending',%s,%s)",(mid,u["user_id"],json.dumps(challenge),now()))
            return jsonify(ok=True,challenge={"mcq":mcq,"text":{"q":clues[3]["question"]}})
        if route=="verify/submit" and request.method=="POST":
            u,e=logged()
            if e:return e
            mid=int(b.get("match_id",0)); v=query("SELECT * FROM verifications WHERE match_id=%s",(mid,),True)
            if not v or v["claimant_id"]!=u["user_id"] or v["status"]!="pending":return fail("Verification attempt is unavailable.",403,locked=True)
            m=query("SELECT m.*,l.user_id owner_id,f.user_id finder_id,l.tracking_id lost_tracking,f.tracking_id found_tracking FROM ai_matches m JOIN items l ON l.item_id=m.lost_item_id JOIN items f ON f.item_id=m.found_item_id WHERE m.match_id=%s",(mid,),True)
            ch=json.loads(v["challenge_json"]); ans=b.get("answers",[]); text=b.get("text_answer","")
            mcq_ok=(ans==ch["answers"])
            text_ok=(norm(text)==norm(ch["text_answer"]) or norm_answer(text)==norm_answer(ch["text_answer"]))
            passed=(mcq_ok and text_ok)
            execute("UPDATE verifications SET attempt_count=1,status=%s,mcq_passed=%s,text_passed=%s,completed_at=%s WHERE verification_id=%s",("passed" if passed else "failed",int(mcq_ok),int(text_ok),now(),v["verification_id"]))
            if passed:
                execute("UPDATE ai_matches SET status='verified' WHERE match_id=%s",(mid,))
                audit(u["user_id"],"VERIFICATION_PASSED",f"Ownership verification passed for match {mid}.","success")
                if m:
                    notify(m["finder_id"],"Ownership verified","The owner passed private verification for "+m["found_tracking"]+". Secure chat is now open.","chat",mid)
                    notify(m["owner_id"],"Verification passed","Private ownership check passed for "+m["lost_tracking"]+". You can now coordinate handover.","chat",mid)
                return jsonify(ok=True,passed=True,message="Ownership verified. Secure chat is now unlocked.")
            execute("UPDATE ai_matches SET status='locked' WHERE match_id=%s",(mid,))
            execute("INSERT INTO admin_reviews(verification_id,decision,reason,created_at) VALUES(%s,'pending','Ownership verification failed',%s)",(v["verification_id"],now()))
            audit(u["user_id"],"VERIFICATION_FAILED",f"Verification failed for match {mid}; claim locked for admin review.","warning")
            if m:
                notify(m["owner_id"],"Claim locked for review",f"Verification failed for {m['lost_tracking']}. The claim is locked and sent to an administrator.","matches",mid)
                notify(m["finder_id"],"Claim escalated to admin",f"A verification attempt for {m['found_tracking']} failed and was locked for admin review.","matches",mid)
                notify_admins("Suspicious claim flagged",f"Verification failed for {m['lost_tracking']} vs {m['found_tracking']}. Review required.","admin",mid)
            return fail("Verification failed. The claim is locked and escalated to an administrator.",403,locked=True)
        if route=="chat/messages":
            u,e=logged()
            if e:return e
            mid=request.args.get("match_id",type=int); m=chat_access(mid,u["user_id"])
            if not m:return fail("Chat is locked until ownership is verified.",403)
            after=request.args.get("after",0,type=int)
            msgs=query("SELECT message_id,sender_id,message_text,sent_at FROM messages WHERE match_id=%s AND message_id>%s ORDER BY message_id",(mid,after))
            execute("UPDATE notifications SET is_read=1 WHERE user_id=%s AND match_id=%s AND link_view='chat' AND is_read=0",(u["user_id"],mid))
            other=m["finder_name"] if u["user_id"]==m["owner_id"] else m["owner_name"]
            hand=query("SELECT * FROM handovers WHERE match_id=%s",(mid,),True)
            fu=query("SELECT upi_id,trust_points FROM users WHERE user_id=%s",(m["finder_id"],),True)
            f_pts=int(fu["trust_points"] or 0) if fu else 0
            f_tier=cashback_tier(f_pts)
            return jsonify(ok=True,messages=[{"id":x["message_id"],"mine":x["sender_id"]==u["user_id"],"sender":"You" if x["sender_id"]==u["user_id"] else other,"text":x["message_text"],"sent_at":str(x["sent_at"])} for x in msgs],counterpart=other,tracking_id=m["lost_tracking"],status=m["status"],is_owner=u["user_id"]==m["owner_id"],finder_upi=(fu["upi_id"] if fu else None),finder_points=f_pts,finder_tier=f_tier,handover=({"meetup_location":hand["meetup_location"],"status":hand["status"],"confirmed_at":str(hand["confirmed_at"]) if hand["confirmed_at"] else None,"reward_amount":float(hand["reward_amount"] or 0),"reward_method":hand.get("reward_method") or "none","reward_upi":hand.get("reward_upi"),"reward_utr":hand.get("reward_utr"),"reward_status":hand.get("reward_status") or "none"} if hand else None))
        if route=="chat/send" and request.method=="POST":
            u,e=logged()
            if e:return e
            mid=int(b.get("match_id",0)); m=chat_access(mid,u["user_id"])
            if not m:return fail("Chat is locked.",403)
            if m["status"]=="recovered":return fail("Handover is already completed; chat is closed.",400)
            raw_text=b.get("text","")
            text=re.sub(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}","[email hidden]",raw_text)[:1000]
            if not text.strip():return fail("Message cannot be empty.")
            execute("INSERT INTO messages(match_id,sender_id,message_text,sent_at) VALUES(%s,%s,%s,%s)",(mid,u["user_id"],text,now()))
            other_id=m["finder_id"] if u["user_id"]==m["owner_id"] else m["owner_id"]
            notify(other_id,f"New message from {u['name']}",text[:140],"chat",mid)
            return jsonify(ok=True,masked=text!=raw_text)
        if route=="handover/meetup" and request.method=="POST":
            u,e=logged()
            if e:return e
            mid=int(b.get("match_id",0)); m=chat_access(mid,u["user_id"])
            if not m:return fail("Chat is locked.",403)
            if m["status"]=="recovered":return fail("Handover is already completed.",400)
            loc=b.get("location","")
            if loc not in MEETUPS:return fail("Choose an approved public meetup location.")
            execute("INSERT INTO handovers(match_id,meetup_location,proposed_by,status,created_at) VALUES(%s,%s,%s,'pending',%s) ON DUPLICATE KEY UPDATE meetup_location=VALUES(meetup_location),proposed_by=VALUES(proposed_by)",(mid,loc,u["user_id"],now()))
            other_id=m["finder_id"] if u["user_id"]==m["owner_id"] else m["owner_id"]
            audit(u["user_id"],"MEETUP_PROPOSED",f"Meetup location '{loc}' selected for match {mid}.","info")
            notify(other_id,"Meetup location updated",f"{u['name']} selected meetup point: {loc} ({m['lost_tracking']}).","chat",mid)
            return jsonify(ok=True,location=loc)
        if route=="handover/upi_qr":
            u,e=logged()
            if e:return e
            mid=request.args.get("match_id",type=int); m=chat_access(mid,u["user_id"])
            if not m:return fail("Chat is locked.",403)
            try:amt=round(float(request.args.get("amount",0) or 0),2)
            except Exception:amt=0.0
            if amt<=0 or amt>50000:return fail("Enter a reward amount between ₹1 and ₹50,000.")
            fu=query("SELECT name,upi_id FROM users WHERE user_id=%s",(m["finder_id"],),True)
            upi=(request.args.get("upi_id") or (fu["upi_id"] if fu else "") or "").strip()
            if not valid_upi(upi):return fail("Finder UPI ID is not set or invalid (e.g. name@okicici).")
            uri=upi_link(upi,fu["name"] if fu else m["finder_name"],amt,f"FindBack-{m['lost_tracking']}")
            return jsonify(ok=True,upi_id=upi,amount=amt,upi_link=uri,qr_data_url=upi_qr_data_url(uri))
        if route=="handover/reward" and request.method=="POST":
            u,e=logged()
            if e:return e
            mid=int(b.get("match_id",0)); m=chat_access(mid,u["user_id"])
            if not m or u["user_id"]!=m["owner_id"]:return fail("Only the owner can record a handover reward.",403)
            if m["status"]=="recovered":return fail("Handover is already completed.",400)
            ok_r,err_r,rw=parse_handover_reward(b,m["finder_id"])
            if not ok_r:return fail(err_r)
            hand=query("SELECT meetup_location FROM handovers WHERE match_id=%s",(mid,),True)
            loc=(b.get("location") if b.get("location") in MEETUPS else None) or (hand["meetup_location"] if hand and hand["meetup_location"] else MEETUPS[0])
            execute("""INSERT INTO handovers(match_id,meetup_location,proposed_by,status,reward_amount,reward_method,reward_upi,reward_utr,reward_status,created_at)
                       VALUES(%s,%s,%s,'pending',%s,%s,%s,%s,%s,%s)
                       ON DUPLICATE KEY UPDATE meetup_location=COALESCE(meetup_location,VALUES(meetup_location)),reward_amount=VALUES(reward_amount),reward_method=VALUES(reward_method),reward_upi=VALUES(reward_upi),reward_utr=VALUES(reward_utr),reward_status=VALUES(reward_status)""",
                    (mid,loc,u["user_id"],rw["amount"],rw["method"],rw["upi"],rw["utr"],rw["status"],now()))
            if rw["amount"]>0:
                audit(u["user_id"],"HANDOVER_REWARD_RECORDED",f"Owner recorded ₹{rw['amount']:.2f} ({rw['method']}) reward for match {mid}.","info")
                notify(m["finder_id"],"Optional reward recorded",f"{m['owner_name']} recorded a ₹{rw['amount']:.2f} ({rw['method'].upper()}) thank-you reward for {m['lost_tracking']}.","chat",mid)
            return jsonify(ok=True,message=("Reward details saved." if rw["amount"]>0 else "Reward cleared."),reward=rw)
        if route=="handover/confirm" and request.method=="POST":
            u,e=logged()
            if e:return e
            mid=int(b.get("match_id",0)); m=chat_access(mid,u["user_id"])
            if not m or u["user_id"]!=m["owner_id"]:return fail("Only the owner can confirm receipt.",403)
            if m["status"]=="recovered":return fail("Handover has already been confirmed.",400)
            loc=b.get("location")
            hand=query("SELECT meetup_location,reward_amount,reward_method,reward_upi,reward_utr,reward_status FROM handovers WHERE match_id=%s",(mid,),True)
            chosen_loc=loc if loc in MEETUPS else (hand["meetup_location"] if hand and hand["meetup_location"] else MEETUPS[0])
            rw={"amount":float(hand["reward_amount"] or 0) if hand else 0.0,"method":(hand.get("reward_method") or "none") if hand else "none","upi":hand.get("reward_upi") if hand else None,"utr":hand.get("reward_utr") if hand else None,"status":(hand.get("reward_status") or "none") if hand else "none"}
            if any(k in b for k in ("reward_amount","reward_method","reward_upi","reward_utr")):
                ok_r,err_r,rw_new=parse_handover_reward(b,m["finder_id"])
                if not ok_r:return fail(err_r)
                rw=rw_new
            ts=now()
            execute("""INSERT INTO handovers(match_id,meetup_location,proposed_by,status,reward_amount,reward_method,reward_upi,reward_utr,reward_status,confirmed_by,confirmed_at,created_at)
                       VALUES(%s,%s,%s,'completed',%s,%s,%s,%s,%s,%s,%s,%s)
                       ON DUPLICATE KEY UPDATE meetup_location=COALESCE(meetup_location,VALUES(meetup_location)),status='completed',reward_amount=VALUES(reward_amount),reward_method=VALUES(reward_method),reward_upi=VALUES(reward_upi),reward_utr=VALUES(reward_utr),reward_status=VALUES(reward_status),confirmed_by=VALUES(confirmed_by),confirmed_at=VALUES(confirmed_at)""",
                    (mid,chosen_loc,u["user_id"],rw["amount"],rw["method"],rw["upi"],rw["utr"],rw["status"],u["user_id"],ts,ts))
            execute("UPDATE ai_matches SET status='recovered' WHERE match_id=%s",(mid,))
            execute("UPDATE items SET status='recovered' WHERE item_id IN (%s,%s)",(m["lost_item_id"],m["found_item_id"]))
            execute("UPDATE ai_matches SET status='restricted' WHERE match_id<>%s AND status='potential' AND (lost_item_id=%s OR found_item_id=%s)",(mid,m["lost_item_id"],m["found_item_id"]))
            execute("UPDATE users SET trust_points=trust_points+50 WHERE user_id=%s",(m["finder_id"],))
            reward_note=f" Optional reward: ₹{rw['amount']:.2f} ({rw['method']})." if rw["amount"]>0 else ""
            audit(u["user_id"],"HANDOVER_CONFIRMED",f"Item handover confirmed for match {mid} at {chosen_loc}.{reward_note}","success")
            notify(m["finder_id"],"Handover confirmed (+50 trust points)",f"{m['owner_name']} confirmed receiving {m['lost_tracking']} at {chosen_loc}. You earned 50 trust points!{reward_note}","chat",mid)
            notify(m["owner_id"],"Item recovered",f"Handover completed for {m['lost_tracking']} at {chosen_loc}.{reward_note}","chat",mid)
            return jsonify(ok=True,message="Handover confirmed. Item marked as recovered.")
        if route.startswith("admin/"):
            u,e=admin_user()
            if e:return e
            if route=="admin/overview":
                k=query("SELECT (SELECT COUNT(*) FROM items) reports,(SELECT COUNT(*) FROM ai_matches) matches,(SELECT COUNT(*) FROM admin_reviews WHERE decision='pending') flagged,(SELECT COUNT(*) FROM items WHERE status='recovered') recovered",one=True)
                return jsonify(ok=True,kpi=k)
            if route=="admin/reviews":
                rs=query("""SELECT ar.*,v.claimant_id,u.name claimant,u.email claimant_email,m.total_score,m.status match_status,l.tracking_id lost_tracking,f.tracking_id found_tracking
                  FROM admin_reviews ar JOIN verifications v ON v.verification_id=ar.verification_id JOIN users u ON u.user_id=v.claimant_id
                  JOIN ai_matches m ON m.match_id=v.match_id JOIN items l ON l.item_id=m.lost_item_id JOIN items f ON f.item_id=m.found_item_id ORDER BY ar.created_at DESC""")
                return jsonify(ok=True,reviews=[{**x,"total_score":float(x["total_score"]),"created_at":str(x["created_at"]),"decided_at":str(x["decided_at"]) if x["decided_at"] else None} for x in rs])
            if route=="admin/review" and request.method=="POST":
                rid=int(b.get("review_id",0)); decision=b.get("decision"); notes=b.get("notes","").strip()
                if decision not in ("cleared","restricted") or not notes:return fail("Decision notes are required.")
                rv=query("""SELECT ar.*,v.match_id,v.claimant_id,l.user_id owner_id,f.user_id finder_id,l.tracking_id lost_tracking,f.tracking_id found_tracking
                  FROM admin_reviews ar JOIN verifications v ON v.verification_id=ar.verification_id
                  JOIN ai_matches m ON m.match_id=v.match_id JOIN items l ON l.item_id=m.lost_item_id JOIN items f ON f.item_id=m.found_item_id
                  WHERE ar.review_id=%s""",(rid,),True)
                if not rv:return fail("Review not found.",404)
                execute("UPDATE admin_reviews SET admin_id=%s,decision=%s,notes=%s,decided_at=%s WHERE review_id=%s",(u["user_id"],decision,notes,now(),rid))
                execute("UPDATE ai_matches SET status=%s WHERE match_id=%s",("verified" if decision=="cleared" else "restricted",rv["match_id"]))
                execute("UPDATE verifications SET status=%s WHERE verification_id=%s",("admin_cleared" if decision=="cleared" else "failed",rv["verification_id"]))
                audit(u["user_id"],"ADMIN_OVERRIDE_CLEAR" if decision=="cleared" else "ADMIN_KEEP_RESTRICTED",notes,"warning")
                if decision=="cleared":
                    notify(rv["owner_id"],"Claim cleared by admin",f"Administrator cleared {rv['lost_tracking']}. Secure chat is now unlocked.","chat",rv["match_id"])
                    notify(rv["finder_id"],"Claim cleared by admin",f"Administrator cleared {rv['found_tracking']}. Secure chat is now unlocked.","chat",rv["match_id"])
                else:
                    notify(rv["owner_id"],"Claim kept restricted",f"Administrator kept {rv['lost_tracking']} restricted: {notes}","matches",rv["match_id"])
                return jsonify(ok=True,message="Admin decision saved.")
            if route=="admin/matches":
                rs=query("""SELECT m.*,l.tracking_id lost_tracking,l.item_name lost_name,f.tracking_id found_tracking,f.item_name found_name
                  FROM ai_matches m JOIN items l ON l.item_id=m.lost_item_id JOIN items f ON f.item_id=m.found_item_id
                  ORDER BY m.created_at DESC""")
                return jsonify(ok=True,matches=[{**x,
                    "image_score":float(x["image_score"]) if x["image_score"] is not None else None,
                    "text_score":float(x["text_score"]),"location_score":float(x["location_score"]),
                    "total_score":float(x["total_score"]),
                    "distance_km":float(x["distance_km"]) if x["distance_km"] is not None else None,
                    "created_at":str(x["created_at"])} for x in rs])
            if route=="admin/items":
                rs=query("SELECT i.*,u.name reporter FROM items i JOIN users u ON u.user_id=i.user_id ORDER BY i.created_at DESC")
                return jsonify(ok=True,items=[{**x,"latitude":float(x["latitude"]) if x["latitude"] is not None else None,"longitude":float(x["longitude"]) if x["longitude"] is not None else None,"event_at":str(x["event_at"]) if x["event_at"] else None,"created_at":str(x["created_at"])} for x in rs])
            if route=="admin/users":
                rs=query("SELECT u.user_id,u.name,u.email,u.phone,u.role,u.status,u.trust_points,u.created_at,(SELECT COUNT(*) FROM items i WHERE i.user_id=u.user_id) reports FROM users u ORDER BY created_at DESC")
                return jsonify(ok=True,users=[{**x,"created_at":str(x["created_at"])} for x in rs])
            if route=="admin/user_status" and request.method=="POST":
                st=b.get("status"); uid_t=int(b.get("user_id",0))
                if st not in ("active","suspended"):return fail("Invalid user status.")
                _,rc=execute("UPDATE users SET status=%s WHERE user_id=%s AND role<>'admin'",(st,uid_t))
                if not rc:return fail("User not found or cannot be modified.",404)
                audit(u["user_id"],"ADMIN_USER_STATUS",f"User {uid_t} set to {st}.","warning")
                return jsonify(ok=True,message="User status updated.")
            if route=="admin/item_status" and request.method=="POST":
                st=b.get("status"); iid_t=int(b.get("item_id",0))
                if st not in ("active","closed"):return fail("Invalid report status.")
                _,rc=execute("UPDATE items SET status=%s WHERE item_id=%s AND status<>'recovered'",(st,iid_t))
                if not rc:return fail("Report not found or already recovered.",400)
                audit(u["user_id"],"ADMIN_ITEM_STATUS",f"Report {iid_t} set to {st}.","info")
                return jsonify(ok=True,message="Report status updated.")
            if route=="admin/audit":
                rs=query("SELECT a.*,u.name actor FROM audit_logs a LEFT JOIN users u ON u.user_id=a.user_id ORDER BY created_at DESC LIMIT 250")
                return jsonify(ok=True,logs=[{**x,"created_at":str(x["created_at"])} for x in rs])
            if route=="admin/cashback":
                rs=query("""SELECT c.*,u.name finder_name,u.email finder_email,ow.name owner_name,l.tracking_id lost_tracking
                  FROM cashback_rewards c JOIN users u ON u.user_id=c.user_id
                  LEFT JOIN users ow ON ow.user_id=c.owner_id
                  LEFT JOIN ai_matches m ON m.match_id=c.match_id LEFT JOIN items l ON l.item_id=m.lost_item_id
                  ORDER BY c.created_at DESC""")
                out=[]
                for x in rs:
                    out.append({**x,"rate_per_pt":float(x["rate_per_pt"]),"amount_inr":float(x["amount_inr"]),
                        "created_at":str(x["created_at"]),"paid_at":str(x["paid_at"]) if x["paid_at"] else None})
                return jsonify(ok=True,claims=out)
        return fail("Not found.",404)
    except Exception as ex:
        app.logger.exception("FindBack API error")
        return fail("Something went wrong on the server. Check the terminal log.",500)
def run_matching(item_id,typ):
    new=query("SELECT i.*,im.features FROM items i LEFT JOIN item_images im ON im.item_id=i.item_id WHERE i.item_id=%s",(item_id,),True)
    if not new:return 0
    others=query("SELECT i.*,im.features FROM items i LEFT JOIN item_images im ON im.item_id=i.item_id WHERE i.type=%s AND i.status='active' AND i.user_id<>%s",( "found" if typ=="lost" else "lost",new["user_id"]))
    count=0
    for other in others:
        lost,found=(new,other) if typ=="lost" else (other,new)
        ca=norm(lost.get("category","")); cb=norm(found.get("category",""))
        im,tx,loc,dist,total,w=score_pair(lost,found)
        if ca and cb and ca!=cb and "other" not in (ca,cb) and tx<25:continue
        if total<40:continue
        mid,rc=execute("INSERT IGNORE INTO ai_matches(lost_item_id,found_item_id,image_score,text_score,location_score,total_score,distance_km,status,created_at) VALUES(%s,%s,%s,%s,%s,%s,%s,'potential',%s)",
            (lost["item_id"],found["item_id"],im,tx,loc,total,dist,now()))
        if rc:
            count+=1
            audit(None,"AI_MATCH",f"Potential match {lost['tracking_id']} <-> {found['tracking_id']} scored {total:.1f}% (suggestion only, not proof of ownership).","info")
            notify(lost["user_id"],"Potential AI match found",f"{found['item_name']} ({found['tracking_id']}) matched your lost report ({total:.0f}%). Complete private verification to unlock chat.","matches",mid)
            notify(found["user_id"],"Potential AI match found",f"Your found report {found['tracking_id']} matched a lost report ({total:.0f}%). Waiting for owner verification.","matches",mid)
    return count
def chat_access(mid,uid):
    return query("""SELECT m.status,m.lost_item_id,m.found_item_id,l.user_id owner_id,f.user_id finder_id,lo.name owner_name,fi.name finder_name,l.tracking_id lost_tracking
      FROM ai_matches m JOIN items l ON l.item_id=m.lost_item_id JOIN items f ON f.item_id=m.found_item_id
      JOIN users lo ON lo.user_id=l.user_id JOIN users fi ON fi.user_id=f.user_id
      LEFT JOIN verifications v ON v.match_id=m.match_id
      WHERE m.match_id=%s AND (l.user_id=%s OR f.user_id=%s)
      AND (m.status IN ('verified','recovered') OR v.status='admin_cleared')""",(mid,uid,uid),True)
@app.after_request
def no_cache(resp):
    if request.path.startswith("/static/") or request.path == "/":
        resp.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    return resp
@app.errorhandler(404)
def not_found(_):return fail("Page not found.",404)
if __name__=="__main__":
    app.run(host="127.0.0.1",port=5000,debug=True)
