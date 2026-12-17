import os, requests, unicodedata, re, json
from flask import Flask, request, jsonify
from flask_cors import CORS

app = Flask(__name__)
CORS(app)

VERIFY_TOKEN = "newtel123"
OA_ACCESS_TOKEN = os.environ.get("ZALO_OA_ACCESS_TOKEN", "")
GEMINI_KEY = os.environ.get("GEMINI_API_KEY", "")
STAFF_IDS = [x.strip() for x in os.environ.get("STAFF_ZALO_IDS", "").split(",") if x.strip()]
CSKH_GROUP_ID = os.environ.get("CSKH_GROUP_ID", "ab4ee2ae64c00d9ed4d1").strip()

# 4 CHE DO: gemini / mau / hoc / off
# Mac dinh TAT, chi doi khi ban chon va bam Luu tren web
MODE_FILE = "agent_mode.txt"
TRAINING_FILE = "training.json"

def doc_agent_mode():
    try:
        if os.path.exists(MODE_FILE):
            mode = open(MODE_FILE, "r", encoding="utf-8").read().strip().lower()
            if mode in ["gemini", "mau", "hoc", "off"]:
                return mode
    except Exception as e:
        print("DOC AGENT_MODE LOI:", e)
    return "off"

def luu_agent_mode(mode):
    open(MODE_FILE, "w", encoding="utf-8").write(mode)
    print("DA LUU AGENT_MODE:", mode)

AGENT_MODE = doc_agent_mode()
print("KHOI DONG BACKEND - AGENT_MODE =", AGENT_MODE)

CONVERSATIONS = []
LEADS = []
DA_XU_LY = set()
THONG_TIN_KHACH = {}
CAU_HOI_CUOI = {}  # user_id -> cau hoi gan nhat cua khach, de ghep cap hoc

def doc_training():
    try:
        if os.path.exists(TRAINING_FILE):
            return json.load(open(TRAINING_FILE, "r", encoding="utf-8"))
    except Exception as e:
        print("DOC TRAINING LOI:", e)
    return []

def luu_training(data):
    json.dump(data, open(TRAINING_FILE, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

TRAINING = doc_training()  # [{"q":..., "a":..., "status":"cho_duyet/da_duyet"}]

def bo_dau(s):
    return ''.join(c for c in unicodedata.normalize('NFD', s.lower()) if unicodedata.category(c) != 'Mn').replace('đ','d')

def bat_sdt(text):
    m = re.search(r'(0[35789]\d{8})', text.replace(" ","").replace(".","").replace("-",""))
    return m.group(1) if m else ""

def bat_mst(text):
    # Ma so thue 10 so, hoac 10 so - 3 so
    m = re.search(r'\b(\d{10}(?:-\d{3})?)\b', text.replace(" ",""))
    if m and not bat_sdt(text) == m.group(1):
        return m.group(1)
    return ""

def bat_ten(text):
    mau = [
        r'(?:em|anh|chi|chị|mình|minh|tôi|toi)\s+(?:là|la)\s+([A-ZÀ-Ỹ][a-zà-ỹ]+(?:\s+[A-ZÀ-Ỹ][a-zà-ỹ]+){0,3})',
        r'(?:tên|ten|họ tên|ho ten)\s+(?:em|anh|chi|chị|mình|minh)?\s*(?:là|la)?\s+([A-ZÀ-Ỹ][a-zà-ỹ]+(?:\s+[A-ZÀ-Ỹ][a-zà-ỹ]+){0,3})',
    ]
    for p in mau:
        m = re.search(p, text.strip(), re.IGNORECASE)
        if m:
            return m.group(1).strip().title()
    return ""

def phan_loai(text):
    t = bo_dau(text)
    for tu in ["khong ky","khong nop","khong dang nhap","quen mat khau","xoa chung thu","loi","thue","bhxh","dich vu cong","khong nhan","khong vao duoc"]:
        if tu in t: return "KY_THUAT"
    for tu in ["gia han","lam moi","cks moi","chu ky so moi","muon mua","bao gia","gia bao nhieu","bao nhieu tien","dang ky","can lam","mua"]:
        if tu in t: return "MUA_GIA_HAN"
    for tu in ["ho so","hoa don","chung tu","cccd","dkkd","quy trinh","can giay to","thu tuc","ultra"]:
        if tu in t: return "NGHIEP_VU"
    return "CHUA_RO"

def tim_mau_da_duyet(text):
    t = bo_dau(text)
    best, best_score = None, 0
    for item in TRAINING:
        if item.get("status") != "da_duyet":
            continue
        q = bo_dau(item.get("q",""))
        score = sum(1 for w in q.split() if len(w) > 2 and w in t)
        if score > best_score:
            best, best_score = item, score
    return best.get("a") if best and best_score >= 2 else None

def mau_cung(text, loai):
    if loai == "MUA_GIA_HAN":
        if 'gia han' in bo_dau(text):
            return "Da em gui Anh/Chi bang gia gia han da gom VAT: 1 nam 1.251.818d, 2 nam 2.152.145d, 3 nam 2.856.109d. Gia han som duoc cong don thoi gian con lai a."
        return "Da em gui Anh/Chi bang gia CKS moi da gom VAT: 6 thang 962.182d gom 500.000d Token, 1 nam 1.791.818d gom Token, 2 nam 2.692.145d gom Token, 3 nam 3.052.473d mien phi Token."
    if loai == "KY_THUAT":
        return "Da Anh/Chi dang bi loi gi a? Anh/Chi chup man hinh loi gui em xem truoc nhe."
    if loai == "NGHIEP_VU":
        return "Da ho so ben em can CCCD goc nguoi dai dien va DKKD day du cac mat a. Sau do Anh/Chi cam CKS, gui ID + mat khau UltraViewer de ben em ky ho so dien tu cho minh."
    return "Da em chao Anh/Chi a, em la tro ly Newtel Telecom."

def goi_gemini(cau_khach, tt, loai):
    if not GEMINI_KEY:
        return None
    prompt = (
        "Ban la nhan vien truc ngoai gio cua Newtel Telecom, ten la Mai. Noi tu nhien nhu nguoi that nhan Zalo, xung ho Anh/Chi, ngan gon, moi tin hoi toi da 1 cau.\n"
        "Day la ngoai gio hanh chinh. Nhiem vu chinh: phan loai khach va xin Ho ten + So dien thoai + Ma so thue cong ty, roi hen trong gio hanh chinh ben minh se lien he lai. Khong tu xu ly sau ve ky thuat ngoai gio.\n"
        "Loai khach: " + loai + " (KY_THUAT / MUA_GIA_HAN / NGHIEP_VU)\n"
        "Neu khach hoi gia mua/gia han thi bao gia truc tiep: CKS moi gom VAT 6 thang 962.182d gom Token, 1 nam 1.791.818d gom Token, 2 nam 2.692.145d gom Token, 3 nam 3.052.473d mien phi Token. Gia han gom VAT 1 nam 1.251.818d, 2 nam 2.152.145d, 3 nam 2.856.109d, gia han som cong don thoi gian con lai.\n"
        "Neu hoi nghiep vu: ho so can CCCD goc nguoi dai dien + DKKD day du, cam CKS, gui ID + mat khau UltraViewer de ky ho so. Khong bia quy dinh khac.\n"
        "Thong tin da co: Ten=" + (tt.get("ten") or "chua co") + ", SDT=" + (tt.get("sdt") or "chua co") + ", MST=" + (tt.get("mst") or "chua co") + "\n"
        "Khach vua nhan: " + cau_khach + "\nBan tra loi:"
    )
    for model in ["gemini-3.5-flash-lite", "gemini-3.8-flash"]:
        try:
            url = "https://generativelanguage.googleapis.com/v1beta/models/" + model + ":generateContent?key=" + GEMINI_KEY
            r = requests.post(url, json={"contents": [{"parts": [{"text": prompt}]}]}, timeout=25)
            print("GEMINI " + model + " RESULT:", r.status_code, r.text[:400])
            if r.status_code == 200:
                return r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
        except Exception as e:
            print("GEMINI ERROR:", e)
    return None

def send_to_zalo(user_id, text):
    if not OA_ACCESS_TOKEN: return
    r = requests.post("https://openapi.zalo.me/v3.0/oa/message/cs",
        json={"recipient": {"user_id": user_id}, "message": {"text": text}},
        headers={"Content-Type": "application/json", "access_token": OA_ACCESS_TOKEN}, timeout=15)
    print("SEND ZALO RESULT:", r.status_code, r.text[:400])

def send_to_group(group_id, text):
    if not OA_ACCESS_TOKEN or not group_id: return False
    headers = {"Content-Type": "application/json", "access_token": OA_ACCESS_TOKEN}
    r = requests.post("https://openapi.zalo.me/v3.0/oa/message/group",
        json={"recipient": {"group_id": group_id}, "message": {"text": text}}, headers=headers, timeout=15)
    print("SEND GROUP RESULT:", r.status_code, r.text[:600])
    if r.status_code == 200 and '"error":0' in r.text.replace(" ",""):
        return True
    r2 = requests.post("https://openapi.zalo.me/v3.0/oa/message/cs",
        json={"recipient": {"group_id": group_id}, "message": {"text": text}}, headers=headers, timeout=15)
    print("SEND GROUP CS RESULT:", r2.status_code, r2.text[:600])
    return r2.status_code == 200

def day_len_nhom(user_id, tt):
    nhan = {"KY_THUAT":"[KY THUAT]","MUA_GIA_HAN":"[MUA/GIA HAN]","NGHIEP_VU":"[NGHIEP VU]"}.get(tt.get("loai",""),"[CAN HO TRO]")
    tin = (nhan + " KHACH NGOAI GIO - CSKH NEWTEL-CA\n"
           "Ho ten: " + tt["ten"] + "\n"
           "So dien thoai: " + tt["sdt"] + "\n"
           "Ma so thue cong ty: " + tt["mst"] + "\n"
           "Noi dung can ho tro: " + tt["noi_dung"] + "\n"
           "Khach ID: " + str(user_id))
    LEADS.append({"user": user_id, **tt})
    print("DAY LEN NHOM CSKH:", tin)
    if not send_to_group(CSKH_GROUP_ID, tin):
        for staff_id in STAFF_IDS:
            if staff_id != user_id:
                send_to_zalo(staff_id, tin)
    tt["da_day_cskh"] = True

def hoc_tu_nhan_vien(user_id, cau_tra_loi_nhan_vien):
    # Chi hoc khi dang o che do hoc, va chi hoc cau cua nhan vien
    if AGENT_MODE != "hoc":
        return
    cau_hoi = CAU_HOI_CUOI.get(user_id, "")
    if not cau_hoi or not cau_tra_loi_nhan_vien:
        print("HOC: CHUA CO CAP HOI-DAP DE HOC")
        return
    for item in TRAINING:
        if item.get("q") == cau_hoi and item.get("a") == cau_tra_loi_nhan_vien:
            print("HOC: CAP NAY DA CO, BO QUA")
            return
    TRAINING.append({"q": cau_hoi, "a": cau_tra_loi_nhan_vien, "status": "cho_duyet"})
    luu_training(TRAINING)
    print("HOC: DA LUU CAP HOI-DAP CHO DUYET:", cau_hoi, "=>", cau_tra_loi_nhan_vien)

@app.route("/")
def home():
    return "Newtel OA Backend OK - AGENT_MODE=" + AGENT_MODE

@app.route('/test123')
def test123():
    return "TEST OK"

@app.route('/zalo_verifier<name>.html')
def v1(name):
    return "There Is No Limit To What You Can Accomplish Using Zalo!"

@app.route('/webhook/zalo-oa/zalo_verifier<name>.html')
def v2(name):
    return "There Is No Limit To What You Can Accomplish Using Zalo!"

@app.route("/api/settings", methods=["GET"])
def get_settings():
    return jsonify({"agent_mode": AGENT_MODE})

@app.route("/api/settings", methods=["POST"])
def set_settings():
    global AGENT_MODE
    mode = str((request.get_json(silent=True) or {}).get("agent_mode","")).strip().lower()
    if mode in ["gemini","mau","hoc","off"]:
        AGENT_MODE = mode
        luu_agent_mode(mode)
        return jsonify({"status":"ok","agent_mode":AGENT_MODE})
    return jsonify({"status":"error"}), 400

@app.route("/api/training", methods=["GET"])
def get_training():
    return jsonify(TRAINING)

@app.route("/api/training/approve", methods=["POST"])
def approve_training():
    data = request.get_json(silent=True) or {}
    idx = data.get("index")
    if isinstance(idx, int) and 0 <= idx < len(TRAINING):
        TRAINING[idx]["status"] = "da_duyet"
        luu_training(TRAINING)
        return jsonify({"status":"ok"})
    return jsonify({"status":"error"}), 400

@app.route("/webhook/zalo-oa", methods=["GET"])
@app.route("/webhook/zalo-oa/", methods=["GET"])
def verify_webhook():
    if request.args.get("hub.mode") == "subscribe" and request.args.get("hub.verify_token") == VERIFY_TOKEN and request.args.get("hub.challenge"):
        return request.args.get("hub.challenge"), 200
    return """<html><head><meta name="zalo-platform-site-verification" content="SjoX4Ahv3nzKn8KYJ1aq247Jvn-jfJP1C3Cn" /></head><body>There Is No Limit To What You Can Accomplish Using Zalo!</body></html>""", 200

@app.route("/webhook/zalo-oa", methods=["POST"])
@app.route("/webhook/zalo-oa/", methods=["POST"])
def webhook_post():
    data = request.get_json(silent=True) or {}
    print("ZALO WEBHOOK:", data)
    print("AGENT_MODE HIEN TAI:", AGENT_MODE)
    try:
        event = data.get("event_name","")
        if event == "user_send_group_text":
            print("TIN TRONG NHOM CSKH - GROUP_ID:", data.get("recipient",{}).get("id",""))
            return jsonify({"status":"ok"}), 200

        # Nhan vien / OA nhan tay cho khach -> dung de HOC o che do hoc
        if event in ["oa_send_text", "oa_send_group_text"]:
            # oa_send_text: recipient la khach, message la cau nhan vien tra loi
            khach_id = data.get("recipient",{}).get("id","")
            cau_nhan_vien = data.get("message",{}).get("text","")
            print("OA/NHAN VIEN GUI:", khach_id, cau_nhan_vien)
            if event == "oa_send_text":
                hoc_tu_nhan_vien(khach_id, cau_nhan_vien)
            return jsonify({"status":"ok"}), 200

        if event == "user_send_text":
            sender = data.get("sender",{}).get("id","")
            msg = data.get("message",{}).get("text","")
            msg_id = data.get("message",{}).get("msg_id","") or (sender+"|"+msg)
            if msg_id in DA_XU_LY:
                return jsonify({"status":"ok"}), 200
            DA_XU_LY.add(msg_id)
            if not sender or not msg:
                return jsonify({"status":"ok"}), 200

            CAU_HOI_CUOI[sender] = msg
            if sender not in THONG_TIN_KHACH:
                THONG_TIN_KHACH[sender] = {"ten":"","sdt":"","mst":"","noi_dung":"","loai":"","da_day_cskh":False}
            tt = THONG_TIN_KHACH[sender]
            loai = phan_loai(msg)
            if loai != "CHUA_RO":
                tt["loai"] = loai
                if not tt["noi_dung"]:
                    tt["noi_dung"] = msg
            if bat_sdt(msg): tt["sdt"] = bat_sdt(msg)
            if bat_mst(msg): tt["mst"] = bat_mst(msg)
            if bat_ten(msg): tt["ten"] = bat_ten(msg)
            print("PHAN LOAI:", tt.get("loai") or loai, "| THONG TIN:", tt)

            # Che do 4: TAT - chi luu, khong tra loi, khong hoc
            if AGENT_MODE == "off":
                print("AGENT DANG TAT - CHI LUU TIN")
                CONVERSATIONS.append({"user":sender,"q":msg,"a":"(Agent dang tat)","loai":tt.get("loai","")})
                return jsonify({"status":"ok"}), 200

            # Che do 3: DOC VA HOC - doc tham, khong chen vao nhan khach
            if AGENT_MODE == "hoc":
                print("AGENT DANG HOC - CHI DOC, KHONG TRA LOI KHACH")
                CONVERSATIONS.append({"user":sender,"q":msg,"a":"(Dang hoc - nhan vien tra loi tay)","loai":tt.get("loai","")})
                return jsonify({"status":"ok"}), 200

            # Che do 2: MAU DA HUAN LUYEN - tiet kiem token
            if AGENT_MODE == "mau":
                answer = tim_mau_da_duyet(msg) or mau_cung(msg, tt.get("loai") or loai)
            # Che do 1: GEMINI NGOAI GIO
            else:
                answer = goi_gemini(msg, tt, tt.get("loai") or loai) or mau_cung(msg, tt.get("loai") or loai)

            # Xin du Ho ten + SDT + MST khi tra loi ngoai gio
            # Gemini da tu hoi roi thi khong cong them cau hoi trung lap nua
            if not tt["da_day_cskh"] and AGENT_MODE == "mau":
                thieu = []
                if not tt["ten"]: thieu.append("họ tên")
                if not tt["sdt"]: thieu.append("số điện thoại")
                if not tt["mst"]: thieu.append("mã số thuế công ty")
                if thieu:
                    answer = answer + "\nHiện tại ngoài giờ hành chính ạ. Anh/Chị cho em xin " + ", ".join(thieu) + " để trong giờ hành chính bên em liên hệ lại hỗ trợ mình nhé?"
                elif not tt["noi_dung"]:
                    answer = answer + "\nAnh/Chị cần hỗ trợ nội dung gì ạ? Kỹ thuật, mua/gia hạn hay hồ sơ ạ?"

            if tt["ten"] and tt["sdt"] and tt["mst"] and tt["noi_dung"] and not tt["da_day_cskh"]:
                day_len_nhom(sender, tt)
                answer = ("Dạ em cảm ơn " + tt["ten"] + " ạ. Em đã ghi nhận thông tin của mình rồi. "
                          "Trong giờ hành chính bên em sẽ liên hệ lại số " + tt["sdt"] + " để hỗ trợ mình nhé.")

            print("AGENT ANSWER:", answer)
            CONVERSATIONS.append({"user":sender,"q":msg,"a":answer,"loai":tt.get("loai","")})
            send_to_zalo(sender, answer)
    except Exception as e:
        print("WEBHOOK ERROR:", e)
    return jsonify({"status":"ok"}), 200

@app.route("/api/conversations")
def api_conversations():
    return jsonify(CONVERSATIONS)

@app.route("/api/leads")
def api_leads():
    return jsonify(LEADS)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 10000)))
