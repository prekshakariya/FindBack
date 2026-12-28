"""Generate OpenCV feature vectors for the two bundled demonstration images."""
import os, mysql.connector, cv2, json
from app import DB_CONFIG, UPLOAD_DIR, img_features
con=mysql.connector.connect(**DB_CONFIG); cur=con.cursor(dictionary=True)
cur.execute("SELECT image_id,file_path FROM item_images WHERE features IS NULL")
for row in cur.fetchall():
    path=os.path.join(UPLOAD_DIR,row["file_path"])
    features=img_features(path) if os.path.exists(path) else None
    if features:
        cur2=con.cursor()
        cur2.execute("UPDATE item_images SET features=%s WHERE image_id=%s",(json.dumps(features),row["image_id"]))
        con.commit(); cur2.close()
cur.close(); con.close()
print("Seed image features are ready.")
