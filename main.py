#!/usr/bin/env python3 
"""
🚀 YST STORE - منصة عربية متكاملة
✅ نظيف تماماً بدون بيانات تجريبية
✅ لوحة تحكم متكاملة للإدمن
✅ لوحة خاصة للمطورين
✅ نظام إعلانات مدفوع
✅ نظام ملفات شخصية
✅ واجهة زرقاء غامقة + وضع ليلي
"""

import os, json, sqlite3, hashlib, secrets, time, requests, uuid, threading
from datetime import datetime, timedelta
from flask import Flask, request, jsonify, send_file, render_template_string, session
from flask_cors import CORS
import qrcode, base64, logging
from io import BytesIO
from decimal import Decimal, ROUND_DOWN
from functools import wraps
import re

# ========== تنظيف الملفات القديمة ==========
print("🔵 جاري إعداد النظام الاحترافي...")
for db_file in ["yst_store.db", "yst_store_pro.db"]:
    if os.path.exists(db_file):
        os.remove(db_file)
        print(f"✅ تم حذف {db_file}")

import shutil
for folder in ["uploads", "static"]:
    if os.path.exists(folder):
        shutil.rmtree(folder)
        print(f"✅ تم حذف مجلد {folder}")

# ========== الإعدادات ==========
class Config:
    # معلومات المنصة
    APP_NAME = "🚀 YST STORE"
    VERSION = "1.0.0"
    
    # أمان
    SECRET_KEY = secrets.token_hex(32)
    
    # 🔥 عنوان Bitcoin الحقيقي للمتجر
    STORE_BITCOIN_ADDRESS = "186DuB3DnvXvZQqxKvQgVYrs5LW9NXtLdr"
    
    # 💰 العمولة (10% للمتجر، 90% للمطور)
    STORE_COMMISSION = 0.10
    
    # 📈 إعدادات الإعلانات
    ADS_COST_PER_CLICK = 0.01  # دولار لكل نقرة
    ADS_COST_PER_DAY = 5.00    # دولار لكل يوم ظهور مميز
    ADS_MIN_BUDGET = 10.00     # أقل ميزانية للإعلان
    
    # 🌐 إعدادات السيرفر
    HOST = "0.0.0.0"
    PORT = 8087
    DEBUG = True
    
    # ⚙️ إعدادات البلوك تشين
    MIN_CONFIRMATIONS = 3
    BLOCKCHAIN_API_URL = "https://blockchain.info"
    PAYMENT_TIMEOUT_HOURS = 24
    
    # 🎨 الألوان (أزرق غامق احترافي)
    PRIMARY_COLOR = "#0d1b2a"
    SECONDARY_COLOR = "#1b263b"
    ACCENT_COLOR = "#415a77"
    LIGHT_ACCENT = "#778da9"
    SUCCESS_COLOR = "#2a9d8f"
    WARNING_COLOR = "#e9c46a"
    DANGER_COLOR = "#e63946"
    LIGHT_COLOR = "#f1faee"
    DARK_COLOR = "#0a192f"
    
    # 🌙 ألوان الوضع الليلي
    NIGHT_PRIMARY = "#121212"
    NIGHT_SECONDARY = "#1e1e1e"
    NIGHT_ACCENT = "#333333"
    NIGHT_LIGHT = "#e0e0e0"
    
    # 📁 المجلدات
    UPLOAD_FOLDER = "uploads"
    DATABASE_FILE = "yst_store.db"

config = Config()

# ========== إعداد المجلدات ==========
os.makedirs(config.UPLOAD_FOLDER, exist_ok=True)
os.makedirs(os.path.join(config.UPLOAD_FOLDER, "apps"), exist_ok=True)
os.makedirs(os.path.join(config.UPLOAD_FOLDER, "avatars"), exist_ok=True)
os.makedirs(os.path.join(config.UPLOAD_FOLDER, "ads"), exist_ok=True)
os.makedirs("static", exist_ok=True)

# ========== تسجيل الأحداث ==========
logging.basicConfig(
    level=logging.INFO,
    format='[%(asctime)s] %(levelname)s: %(message)s',
    handlers=[
        logging.FileHandler('yst_store.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger('YSTStore')

# ========== تطبيق Flask ==========
app = Flask(__name__)
app.secret_key = config.SECRET_KEY
app.config['UPLOAD_FOLDER'] = config.UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 100 * 1024 * 1024
CORS(app)

# ========== نظام الدفع Bitcoin الحقيقي ==========
class RealBitcoinPayment:
    def __init__(self):
        self.btc_price = self.get_bitcoin_price()
        self.last_price_update = datetime.now()
    
    def get_bitcoin_price(self):
        """جلب سعر Bitcoin الحالي"""
        try:
            response = requests.get(
                "https://api.coingecko.com/api/v3/simple/price?ids=bitcoin&vs_currencies=usd",
                timeout=10
            )
            if response.status_code == 200:
                price = response.json()['bitcoin']['usd']
                logger.info(f"💰 سعر Bitcoin الحالي: ${price:,.2f}")
                return price
        except Exception as e:
            logger.warning(f"⚠️ تعذر جلب سعر Bitcoin: {e}")
        return 65000.00
    
    def update_price(self):
        """تحديث سعر Bitcoin"""
        if (datetime.now() - self.last_price_update).seconds > 300:
            self.btc_price = self.get_bitcoin_price()
            self.last_price_update = datetime.now()
    
    def create_payment_request(self, amount_btc, description=""):
        """إنشاء طلب دفع جديد"""
        try:
            self.update_price()
            
            payment_id = f"yst_{int(time.time())}_{secrets.token_hex(8)}"
            
            btc_amount = Decimal(str(amount_btc)).quantize(
                Decimal('0.00000001'), 
                rounding=ROUND_DOWN
            )
            
            usd_amount = float(btc_amount) * self.btc_price
            bitcoin_address = config.STORE_BITCOIN_ADDRESS
            
            qr_text = f"bitcoin:{bitcoin_address}?amount={btc_amount}&label={description[:50]}"
            qr = qrcode.make(qr_text)
            buffered = BytesIO()
            qr.save(buffered, format="PNG")
            qr_base64 = base64.b64encode(buffered.getvalue()).decode()
            
            expires_at = datetime.now() + timedelta(hours=config.PAYMENT_TIMEOUT_HOURS)
            
            return {
                'success': True,
                'payment_id': payment_id,
                'bitcoin_address': bitcoin_address,
                'amount_btc': float(btc_amount),
                'amount_usd': usd_amount,
                'btc_price': self.btc_price,
                'qr_code': qr_base64,
                'expires_at': expires_at.isoformat(),
                'description': description,
                'message': f'أرسل {btc_amount} BTC إلى العنوان أعلاه'
            }
            
        except Exception as e:
            logger.error(f"❌ خطأ في إنشاء طلب الدفع: {e}")
            return {'success': False, 'error': str(e)}
    
    def verify_payment(self, bitcoin_address, expected_amount, created_after):
        """التحقق من استلام الدفع على Blockchain"""
        try:
            logger.info(f"🔍 التحقق من الدفع لعنوان: {bitcoin_address}")
            
            url = f"{config.BLOCKCHAIN_API_URL}/rawaddr/{bitcoin_address}"
            headers = {'User-Agent': f'{config.APP_NAME}/{config.VERSION}'}
            
            response = requests.get(url, headers=headers, timeout=30)
            
            if response.status_code != 200:
                logger.error(f"❌ فشل الاتصال بالبلوك تشين: {response.status_code}")
                return {
                    'success': False, 
                    'error': f'تعذر الاتصال بالشبكة: {response.status_code}',
                    'paid': False
                }
            
            data = response.json()
            
            recent_transactions = []
            for tx in data.get('txs', [])[:20]:
                tx_time = datetime.fromtimestamp(tx['time'])
                
                if tx_time > created_after:
                    total_received_in_tx = 0
                    confirmations = tx.get('confirmations', 0)
                    
                    for output in tx.get('out', []):
                        if 'addr' in output and output['addr'] == bitcoin_address:
                            amount = output['value'] / 100000000
                            total_received_in_tx += amount
                    
                    if total_received_in_tx > 0:
                        recent_transactions.append({
                            'hash': tx['hash'],
                            'amount': total_received_in_tx,
                            'time': tx_time,
                            'confirmations': confirmations,
                            'block_height': tx.get('block_height')
                        })
            
            valid_transactions = []
            total_received = 0
            
            for tx in recent_transactions:
                if tx['confirmations'] >= config.MIN_CONFIRMATIONS:
                    valid_transactions.append(tx)
                    total_received += tx['amount']
            
            if total_received >= expected_amount and len(valid_transactions) > 0:
                latest_tx = max(valid_transactions, key=lambda x: x['time'])
                
                logger.info(f"✅ تم تأكيد الدفع: {latest_tx['amount']} BTC مع {latest_tx['confirmations']} تأكيد")
                
                return {
                    'success': True,
                    'paid': True,
                    'confirmed': True,
                    'amount_received': total_received,
                    'tx_hash': latest_tx['hash'],
                    'confirmations': latest_tx['confirmations'],
                    'transaction_time': latest_tx['time'].isoformat(),
                    'valid_transactions': len(valid_transactions),
                    'message': f'✅ تم استلام الدفع ({latest_tx["confirmations"]} تأكيد)'
                }
            
            pending_transactions = [tx for tx in recent_transactions if tx['confirmations'] < config.MIN_CONFIRMATIONS]
            pending_amount = sum(tx['amount'] for tx in pending_transactions)
            
            if pending_amount >= expected_amount and len(pending_transactions) > 0:
                latest_pending = max(pending_transactions, key=lambda x: x['time'])
                
                return {
                    'success': True,
                    'paid': True,
                    'confirmed': False,
                    'amount_received': pending_amount,
                    'tx_hash': latest_pending['hash'],
                    'confirmations': latest_pending['confirmations'],
                    'needed_confirmations': config.MIN_CONFIRMATIONS - latest_pending['confirmations'],
                    'message': f'⏳ تم استلام الدفع، بانتظار {config.MIN_CONFIRMATIONS - latest_pending["confirmations"]} تأكيد إضافي'
                }
            
            if total_received > 0 or pending_amount > 0:
                return {
                    'success': True,
                    'paid': False,
                    'partial': True,
                    'total_received': total_received + pending_amount,
                    'pending_amount': pending_amount,
                    'confirmed_amount': total_received,
                    'amount_expected': expected_amount,
                    'message': f'تم استلام {total_received + pending_amount} BTC من {expected_amount} BTC'
                }
            
            return {
                'success': True,
                'paid': False,
                'message': 'لم يتم استلام أي دفعات بعد',
                'last_checked': datetime.now().isoformat()
            }
                
        except requests.exceptions.Timeout:
            logger.error("⏰ انتهت مهلة الاتصال بالبلوك تشين")
            return {
                'success': False, 
                'error': 'انتهت مهلة الاتصال بالبلوك تشين',
                'paid': False
            }
        except Exception as e:
            logger.error(f"❌ خطأ في التحقق من الدفع: {e}")
            return {
                'success': False, 
                'error': str(e),
                'paid': False
            }
    
    def calculate_developer_earnings(self, sale_amount):
        """💰 حساب أرباح المطور"""
        commission = sale_amount * config.STORE_COMMISSION
        developer_share = sale_amount - commission
        
        return {
            'sale_amount': sale_amount,
            'commission': commission,
            'developer_share': developer_share,
            'commission_percentage': config.STORE_COMMISSION * 100
        }

# ========== قاعدة البيانات ==========
class Database:
    def __init__(self):
        self.conn = sqlite3.connect(config.DATABASE_FILE, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.init_database()
    
    def init_database(self):
        cursor = self.conn.cursor()
        
        # 👥 جدول المستخدمين
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL,
                full_name TEXT,
                role TEXT DEFAULT 'user',
                bitcoin_address TEXT,
                avatar TEXT DEFAULT 'default.png',
                balance_btc REAL DEFAULT 0,
                ads_balance_usd REAL DEFAULT 0,
                total_earned_btc REAL DEFAULT 0,
                total_spent_ads_usd REAL DEFAULT 0,
                is_active BOOLEAN DEFAULT 1,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                last_login TIMESTAMP
            )
        ''')
        
        # 📱 جدول التطبيقات
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS apps (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                developer_id INTEGER NOT NULL,
                name TEXT NOT NULL,
                description TEXT NOT NULL,
                price_btc REAL NOT NULL,
                file_name TEXT NOT NULL,
                category TEXT DEFAULT 'عام',
                downloads INTEGER DEFAULT 0,
                sales INTEGER DEFAULT 0,
                revenue_btc REAL DEFAULT 0,
                rating REAL DEFAULT 0,
                is_active BOOLEAN DEFAULT 1,
                featured INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (developer_id) REFERENCES users(id)
            )
        ''')
        
        # 🛒 جدول الطلبات
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                app_id INTEGER NOT NULL,
                amount_btc REAL NOT NULL,
                payment_id TEXT UNIQUE NOT NULL,
                download_code TEXT NOT NULL,
                status TEXT DEFAULT 'pending',
                tx_hash TEXT,
                confirmations INTEGER DEFAULT 0,
                required_confirmations INTEGER DEFAULT 3,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                verified_at TIMESTAMP,
                last_check TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id),
                FOREIGN KEY (app_id) REFERENCES apps(id)
            )
        ''')
        
        # 💰 جدول أرباح المطورين
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS developer_earnings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                developer_id INTEGER NOT NULL,
                amount_btc REAL NOT NULL,
                order_id INTEGER,
                status TEXT DEFAULT 'pending',
                paid_at TIMESTAMP,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (developer_id) REFERENCES users(id),
                FOREIGN KEY (order_id) REFERENCES orders(id)
            )
        ''')
        
        # 📢 جدول الإعلانات
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS advertisements (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                developer_id INTEGER NOT NULL,
                app_id INTEGER NOT NULL,
                budget_usd REAL NOT NULL,
                spent_usd REAL DEFAULT 0,
                clicks INTEGER DEFAULT 0,
                impressions INTEGER DEFAULT 0,
                cpc REAL DEFAULT 0.01,
                status TEXT DEFAULT 'active',
                start_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                end_date TIMESTAMP,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (developer_id) REFERENCES users(id),
                FOREIGN KEY (app_id) REFERENCES apps(id)
            )
        ''')
        
        # 🔔 جدول الإشعارات
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS notifications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                message TEXT NOT NULL,
                type TEXT DEFAULT 'info',
                is_read BOOLEAN DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        ''')
        
        # 💵 جدول معاملات الإعلانات
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS ads_transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                amount_usd REAL NOT NULL,
                type TEXT NOT NULL,
                description TEXT,
                ad_id INTEGER,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id),
                FOREIGN KEY (ad_id) REFERENCES advertisements(id)
            )
        ''')
        
        # ➕ إنشاء حساب إدمن افتراضي (مهم للنظام)
        try:
            admin_password_hash = hashlib.sha256('admin123'.encode()).hexdigest()
            cursor.execute('''
                INSERT OR IGNORE INTO users 
                (username, password_hash, email, full_name, role)
                VALUES (?, ?, ?, ?, ?)
            ''', ('admin', admin_password_hash, 'admin@yststore.com', 'مدير النظام', 'admin'))
            
            self.conn.commit()
            logger.info("✅ تم إنشاء حساب الإدمن الافتراضي")
            logger.info("🔑 اسم المستخدم: admin")
            logger.info("🔑 كلمة المرور: admin123")
            
        except Exception as e:
            logger.warning(f"⚠️ تعذر إنشاء حساب الإدمن: {e}")
        
        self.conn.commit()
        logger.info("✅ قاعدة البيانات جاهزة")
    
    # 👤 دوال المستخدمين
    def register_user(self, username, password, email, full_name=None, role='user', bitcoin_address=None):
        """تسجيل مستخدم جديد"""
        try:
            if not re.match(r'^[a-zA-Z0-9_]{3,30}$', username):
                raise Exception("اسم المستخدم يجب أن يكون بين 3 و30 حرفاً")
            
            if not re.match(r'^[^@]+@[^@]+\.[^@]+$', email):
                raise Exception("بريد إلكتروني غير صالح")
            
            if len(password) < 6:
                raise Exception("كلمة المرور يجب أن تكون 6 أحرف على الأقل")
            
            password_hash = hashlib.sha256(password.encode()).hexdigest()
            
            cursor = self.conn.cursor()
            cursor.execute('''
                INSERT INTO users 
                (username, password_hash, email, full_name, role, bitcoin_address)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (username, password_hash, email, full_name, role, bitcoin_address))
            
            user_id = cursor.lastrowid
            
            cursor.execute('''
                INSERT INTO notifications (user_id, title, message, type)
                VALUES (?, ?, ?, ?)
            ''', (user_id, 'مرحباً بك في YST STORE', 'شكراً لتسجيلك في منصتنا.', 'success'))
            
            self.conn.commit()
            return user_id
            
        except sqlite3.IntegrityError as e:
            if 'UNIQUE constraint failed: users.username' in str(e):
                raise Exception("اسم المستخدم موجود مسبقاً")
            elif 'UNIQUE constraint failed: users.email' in str(e):
                raise Exception("البريد الإلكتروني موجود مسبقاً")
            else:
                raise Exception("حدث خطأ في التسجيل")
        except Exception as e:
            raise Exception(str(e))
    
    def authenticate_user(self, username, password):
        """تسجيل الدخول"""
        try:
            password_hash = hashlib.sha256(password.encode()).hexdigest()
            cursor = self.conn.cursor()
            cursor.execute('''
                SELECT * FROM users 
                WHERE (username = ? OR email = ?) 
                AND password_hash = ? 
                AND is_active = 1
            ''', (username, username, password_hash))
            user = cursor.fetchone()
            
            if user:
                cursor.execute('UPDATE users SET last_login = CURRENT_TIMESTAMP WHERE id = ?', (user['id'],))
                self.conn.commit()
                return dict(user)
            
            return None
            
        except Exception as e:
            logger.error(f"❌ خطأ في المصادقة: {e}")
            return None
    
    def get_user(self, user_id):
        """جلب بيانات مستخدم"""
        cursor = self.conn.cursor()
        cursor.execute('SELECT * FROM users WHERE id = ?', (user_id,))
        user = cursor.fetchone()
        return dict(user) if user else None
    
    def update_user_profile(self, user_id, data):
        """تحديث بيانات المستخدم"""
        try:
            cursor = self.conn.cursor()
            
            updates = []
            params = []
            
            if 'full_name' in data:
                updates.append('full_name = ?')
                params.append(data['full_name'])
            
            if 'bitcoin_address' in data:
                updates.append('bitcoin_address = ?')
                params.append(data['bitcoin_address'])
            
            if 'email' in data:
                cursor.execute('SELECT id FROM users WHERE email = ? AND id != ?', 
                             (data['email'], user_id))
                if cursor.fetchone():
                    raise Exception("البريد الإلكتروني مستخدم من قبل")
                
                updates.append('email = ?')
                params.append(data['email'])
            
            if updates:
                params.append(user_id)
                query = f'UPDATE users SET {", ".join(updates)} WHERE id = ?'
                cursor.execute(query, params)
                self.conn.commit()
            
            return True
        except Exception as e:
            raise Exception(str(e))
    
    def upgrade_to_developer(self, user_id, bitcoin_address=None):
        """ترقية مستخدم إلى مطور"""
        try:
            cursor = self.conn.cursor()
            cursor.execute('''
                UPDATE users 
                SET role = 'developer', bitcoin_address = ?
                WHERE id = ?
            ''', (bitcoin_address, user_id))
            
            cursor.execute('''
                INSERT INTO notifications (user_id, title, message, type)
                VALUES (?, ?, ?, ?)
            ''', (user_id, 'تهانينا!', 'تم ترقيتك إلى حساب مطور.', 'success'))
            
            self.conn.commit()
            return True
        except Exception as e:
            raise Exception(str(e))
    
    # 📱 دوال التطبيقات
    def get_apps(self, category=None, search=None, featured=False, limit=50):
        """جلب التطبيقات"""
        try:
            query = '''
                SELECT a.*, u.username as developer_name 
                FROM apps a 
                JOIN users u ON a.developer_id = u.id 
                WHERE a.is_active = 1
            '''
            params = []
            
            if featured:
                query += ' AND a.featured = 1'
            
            if category and category != 'الكل':
                query += ' AND a.category = ?'
                params.append(category)
            
            if search:
                query += ' AND (a.name LIKE ? OR a.description LIKE ?)'
                params.extend([f'%{search}%', f'%{search}%'])
            
            query += ' ORDER BY a.featured DESC, a.created_at DESC LIMIT ?'
            params.append(limit)
            
            cursor = self.conn.cursor()
            cursor.execute(query, params)
            return [dict(row) for row in cursor.fetchall()]
        except Exception as e:
            logger.error(f"خطأ في جلب التطبيقات: {e}")
            return []
    
    def get_app(self, app_id):
        """جلب تطبيق محدد"""
        cursor = self.conn.cursor()
        cursor.execute('''
            SELECT a.*, u.username as developer_name 
            FROM apps a 
            JOIN users u ON a.developer_id = u.id 
            WHERE a.id = ? AND a.is_active = 1
        ''', (app_id,))
        app = cursor.fetchone()
        return dict(app) if app else None
    
    def add_app(self, developer_id, name, description, price_btc, file_name, category):
        """إضافة تطبيق جديد"""
        try:
            cursor = self.conn.cursor()
            cursor.execute('''
                INSERT INTO apps (developer_id, name, description, price_btc, file_name, category)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (developer_id, name, description, price_btc, file_name, category))
            
            app_id = cursor.lastrowid
            
            cursor.execute('''
                INSERT INTO notifications (user_id, title, message, type)
                VALUES (?, ?, ?, ?)
            ''', (developer_id, 'تم إضافة تطبيق جديد', f'تم إضافة تطبيق {name} بنجاح.', 'success'))
            
            self.conn.commit()
            return app_id
        except Exception as e:
            logger.error(f"خطأ في إضافة التطبيق: {e}")
            return None
    
    def update_app(self, app_id, developer_id, data):
        """تحديث تطبيق"""
        try:
            cursor = self.conn.cursor()
            
            # التحقق من ملكية التطبيق
            cursor.execute('SELECT developer_id FROM apps WHERE id = ?', (app_id,))
            app = cursor.fetchone()
            
            if not app or app['developer_id'] != developer_id:
                raise Exception("ليس لديك صلاحية لتعديل هذا التطبيق")
            
            updates = []
            params = []
            
            if 'name' in data:
                updates.append('name = ?')
                params.append(data['name'])
            
            if 'description' in data:
                updates.append('description = ?')
                params.append(data['description'])
            
            if 'price_btc' in data:
                updates.append('price_btc = ?')
                params.append(data['price_btc'])
            
            if 'category' in data:
                updates.append('category = ?')
                params.append(data['category'])
            
            if updates:
                params.append(app_id)
                query = f'UPDATE apps SET {", ".join(updates)} WHERE id = ?'
                cursor.execute(query, params)
                self.conn.commit()
            
            return True
        except Exception as e:
            raise Exception(str(e))
    
    def delete_app(self, app_id, developer_id):
        """حذف تطبيق"""
        try:
            cursor = self.conn.cursor()
            
            # التحقق من ملكية التطبيق
            cursor.execute('SELECT developer_id FROM apps WHERE id = ?', (app_id,))
            app = cursor.fetchone()
            
            if not app or app['developer_id'] != developer_id:
                raise Exception("ليس لديك صلاحية لحذف هذا التطبيق")
            
            cursor.execute('UPDATE apps SET is_active = 0 WHERE id = ?', (app_id,))
            self.conn.commit()
            
            return True
        except Exception as e:
            raise Exception(str(e))
    
    # 🛒 دوال الطلبات
    def create_order(self, user_id, app_id, amount_btc, payment_id, download_code):
        """إنشاء طلب جديد"""
        try:
            cursor = self.conn.cursor()
            cursor.execute('''
                INSERT INTO orders (user_id, app_id, amount_btc, payment_id, download_code, required_confirmations, last_check)
                VALUES (?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
            ''', (user_id, app_id, amount_btc, payment_id, download_code, config.MIN_CONFIRMATIONS))
            
            order_id = cursor.lastrowid
            
            cursor.execute('''
                INSERT INTO notifications (user_id, title, message, type)
                VALUES (?, ?, ?, ?)
            ''', (user_id, 'طلب شراء جديد', f'تم إنشاء طلب شراء جديد برقم #{order_id}.', 'info'))
            
            self.conn.commit()
            return order_id
        except Exception as e:
            logger.error(f"خطأ في إنشاء الطلب: {e}")
            return None
    
    def update_order_status(self, payment_id, status, tx_hash=None, confirmations=0):
        """تحديث حالة الطلب"""
        try:
            cursor = self.conn.cursor()
            
            cursor.execute('''
                SELECT o.*, a.developer_id, a.name as app_name, u.username 
                FROM orders o 
                JOIN apps a ON o.app_id = a.id 
                JOIN users u ON o.user_id = u.id 
                WHERE o.payment_id = ?
            ''', (payment_id,))
            order = cursor.fetchone()
            
            if not order:
                return False
            
            current_status = order['status']
            
            cursor.execute('''
                UPDATE orders 
                SET status = ?, tx_hash = ?, confirmations = ?, 
                    verified_at = CURRENT_TIMESTAMP, last_check = CURRENT_TIMESTAMP
                WHERE payment_id = ?
            ''', (status, tx_hash, confirmations, payment_id))
            
            if current_status == 'pending' and status in ['paid', 'confirmed']:
                cursor.execute('''
                    UPDATE apps 
                    SET sales = sales + 1, revenue_btc = revenue_btc + ?
                    WHERE id = ?
                ''', (order['amount_btc'], order['app_id']))
                
                earnings = bitcoin_payment.calculate_developer_earnings(order['amount_btc'])
                developer_share = earnings['developer_share']
                
                cursor.execute('''
                    UPDATE users 
                    SET balance_btc = balance_btc + ?, total_earned_btc = total_earned_btc + ?
                    WHERE id = ?
                ''', (developer_share, developer_share, order['developer_id']))
                
                cursor.execute('''
                    INSERT INTO developer_earnings (developer_id, amount_btc, order_id)
                    VALUES (?, ?, ?)
                ''', (order['developer_id'], developer_share, order['id']))
                
                cursor.execute('''
                    INSERT INTO notifications (user_id, title, message, type)
                    VALUES (?, ?, ?, ?)
                ''', (order['user_id'], 'تم تأكيد الدفع', 
                      f'تم تأكيد دفعتك لتطبيق {order["app_name"]}.', 'success'))
                
                cursor.execute('''
                    INSERT INTO notifications (user_id, title, message, type)
                    VALUES (?, ?, ?, ?)
                ''', (order['developer_id'], 'بيع جديد', 
                      f'تم بيع نسخة من تطبيقك {order["app_name"]}.', 'success'))
            
            elif status == 'expired':
                cursor.execute('''
                    INSERT INTO notifications (user_id, title, message, type)
                    VALUES (?, ?, ?, ?)
                ''', (order['user_id'], 'انتهت صلاحية الطلب', 
                      'انتهت صلاحية طلب الشراء.', 'warning'))
            
            self.conn.commit()
            
            logger.info(f"✅ تم تحديث حالة الطلب {payment_id} إلى {status}")
            return True
            
        except Exception as e:
            logger.error(f"❌ خطأ في تحديث حالة الطلب: {e}")
            self.conn.rollback()
            return False
    
    def get_order_by_payment_id(self, payment_id):
        """جلب طلب بواسطة payment_id"""
        cursor = self.conn.cursor()
        cursor.execute('SELECT * FROM orders WHERE payment_id = ?', (payment_id,))
        order = cursor.fetchone()
        return dict(order) if order else None
    
    def get_order_by_download_code(self, app_id, download_code):
        """جلب طلب بواسطة كود التحميل"""
        cursor = self.conn.cursor()
        cursor.execute('''
            SELECT * FROM orders 
            WHERE app_id = ? AND download_code = ? AND status IN ('paid', 'confirmed')
        ''', (app_id, download_code))
        order = cursor.fetchone()
        
        if order:
            cursor.execute('UPDATE apps SET downloads = downloads + 1 WHERE id = ?', (app_id,))
            self.conn.commit()
            return dict(order)
        return None
    
    def get_user_orders(self, user_id):
        """جلب طلبات المستخدم"""
        cursor = self.conn.cursor()
        cursor.execute('''
            SELECT o.*, a.name as app_name 
            FROM orders o 
            JOIN apps a ON o.app_id = a.id 
            WHERE o.user_id = ? 
            ORDER BY o.created_at DESC
        ''', (user_id,))
        return [dict(row) for row in cursor.fetchall()]
    
    # 📢 دوال الإعلانات
    def create_advertisement(self, developer_id, app_id, budget_usd, days=None):
        """إنشاء إعلان جديد"""
        try:
            cursor = self.conn.cursor()
            cursor.execute('SELECT ads_balance_usd FROM users WHERE id = ?', (developer_id,))
            user = cursor.fetchone()
            
            if not user or user['ads_balance_usd'] < budget_usd:
                raise Exception("رصيد الإعلانات غير كافي")
            
            cursor.execute('''
                UPDATE users 
                SET ads_balance_usd = ads_balance_usd - ?, 
                    total_spent_ads_usd = total_spent_ads_usd + ?
                WHERE id = ?
            ''', (budget_usd, budget_usd, developer_id))
            
            end_date = None
            if days:
                end_date = datetime.now() + timedelta(days=days)
            
            cursor.execute('''
                INSERT INTO advertisements 
                (developer_id, app_id, budget_usd, end_date)
                VALUES (?, ?, ?, ?)
            ''', (developer_id, app_id, budget_usd, end_date))
            
            ad_id = cursor.lastrowid
            
            cursor.execute('''
                INSERT INTO ads_transactions (user_id, amount_usd, type, description, ad_id)
                VALUES (?, ?, ?, ?, ?)
            ''', (developer_id, budget_usd, 'deposit', 
                  f'إنشاء إعلان لتطبيق #{app_id}', ad_id))
            
            if days:
                cursor.execute('UPDATE apps SET featured = 1 WHERE id = ?', (app_id,))
            
            cursor.execute('''
                INSERT INTO notifications (user_id, title, message, type)
                VALUES (?, ?, ?, ?)
            ''', (developer_id, 'إعلان جديد', f'تم إنشاء إعلان جديد بميزانية ${budget_usd}.', 'success'))
            
            self.conn.commit()
            return ad_id
            
        except Exception as e:
            logger.error(f"❌ خطأ في إنشاء الإعلان: {e}")
            raise Exception(str(e))
    
    def get_developer_ads(self, developer_id):
        """جلب إعلانات المطور"""
        cursor = self.conn.cursor()
        cursor.execute('''
            SELECT a.*, ap.name as app_name, ap.price_btc 
            FROM advertisements a 
            JOIN apps ap ON a.app_id = ap.id 
            WHERE a.developer_id = ? 
            ORDER BY a.created_at DESC
        ''', (developer_id,))
        return [dict(row) for row in cursor.fetchall()]
    
    def get_all_ads(self):
        """جلب جميع الإعلانات"""
        cursor = self.conn.cursor()
        cursor.execute('''
            SELECT a.*, u.username as developer_name, ap.name as app_name 
            FROM advertisements a 
            JOIN users u ON a.developer_id = u.id 
            JOIN apps ap ON a.app_id = ap.id 
            ORDER BY a.created_at DESC
        ''')
        return [dict(row) for row in cursor.fetchall()]
    
    def record_ad_click(self, ad_id):
        """تسجيل نقرة على الإعلان"""
        try:
            cursor = self.conn.cursor()
            
            cursor.execute('SELECT * FROM advertisements WHERE id = ?', (ad_id,))
            ad = cursor.fetchone()
            
            if not ad:
                return False
            
            cost = config.ADS_COST_PER_CLICK
            
            if ad['spent_usd'] + cost > ad['budget_usd']:
                cursor.execute('UPDATE advertisements SET status = "exhausted" WHERE id = ?', (ad_id,))
                self.conn.commit()
                return False
            
            cursor.execute('''
                UPDATE advertisements 
                SET clicks = clicks + 1, 
                    impressions = impressions + 1,
                    spent_usd = spent_usd + ?
                WHERE id = ?
            ''', (cost, ad_id))
            
            cursor.execute('''
                INSERT INTO ads_transactions (user_id, amount_usd, type, description, ad_id)
                VALUES (?, ?, ?, ?, ?)
            ''', (ad['developer_id'], cost, 'click', f'نقرة على إعلان #{ad_id}', ad_id))
            
            cursor.execute('''
                UPDATE users 
                SET ads_balance_usd = ads_balance_usd + ? 
                WHERE role = "admin"
            ''', (cost,))
            
            self.conn.commit()
            return True
            
        except Exception as e:
            logger.error(f"❌ خطأ في تسجيل النقرة: {e}")
            return False
    
    def add_ads_balance(self, user_id, amount_usd):
        """إضافة رصيد إعلانات"""
        try:
            cursor = self.conn.cursor()
            cursor.execute('''
                UPDATE users 
                SET ads_balance_usd = ads_balance_usd + ? 
                WHERE id = ?
            ''', (amount_usd, user_id))
            
            cursor.execute('''
                INSERT INTO ads_transactions (user_id, amount_usd, type, description)
                VALUES (?, ?, ?, ?)
            ''', (user_id, amount_usd, 'deposit', 'إضافة رصيد إعلانات'))
            
            cursor.execute('''
                INSERT INTO notifications (user_id, title, message, type)
                VALUES (?, ?, ?, ?)
            ''', (user_id, 'إضافة رصيد', f'تم إضافة ${amount_usd} لرصيد إعلاناتك.', 'success'))
            
            self.conn.commit()
            return True
            
        except Exception as e:
            logger.error(f"❌ خطأ في إضافة الرصيد: {e}")
            return False
    
    # 🔔 دوال الإشعارات
    def get_user_notifications(self, user_id, limit=20):
        """جلب إشعارات المستخدم"""
        cursor = self.conn.cursor()
        cursor.execute('''
            SELECT * FROM notifications 
            WHERE user_id = ? 
            ORDER BY created_at DESC 
            LIMIT ?
        ''', (user_id, limit))
        return [dict(row) for row in cursor.fetchall()]
    
    def mark_notification_read(self, notification_id):
        """تحديد إشعار كمقروء"""
        cursor = self.conn.cursor()
        cursor.execute('UPDATE notifications SET is_read = 1 WHERE id = ?', (notification_id,))
        self.conn.commit()
    
    def create_notification(self, user_id, title, message, type='info'):
        """إنشاء إشعار جديد"""
        cursor = self.conn.cursor()
        cursor.execute('''
            INSERT INTO notifications (user_id, title, message, type)
            VALUES (?, ?, ?, ?)
        ''', (user_id, title, message, type))
        self.conn.commit()
    
    # 📊 دوال الإحصائيات
    def get_stats(self):
        """جلب إحصائيات المنصة"""
        cursor = self.conn.cursor()
        
        cursor.execute('SELECT COUNT(*) as count FROM apps WHERE is_active = 1')
        total_apps = cursor.fetchone()['count']
        
        cursor.execute('SELECT COUNT(*) as count FROM users WHERE role = "developer"')
        total_developers = cursor.fetchone()['count']
        
        cursor.execute('SELECT COUNT(*) as count FROM users')
        total_users = cursor.fetchone()['count']
        
        cursor.execute('SELECT SUM(sales) as total FROM apps')
        total_sales = cursor.fetchone()['total'] or 0
        
        cursor.execute('SELECT SUM(downloads) as total FROM apps')
        total_downloads = cursor.fetchone()['total'] or 0
        
        cursor.execute('SELECT SUM(revenue_btc) as total FROM apps')
        total_revenue = cursor.fetchone()['total'] or 0
        
        cursor.execute('SELECT SUM(balance_btc) as total FROM users WHERE role = "developer"')
        developers_balance = cursor.fetchone()['total'] or 0
        
        cursor.execute('SELECT SUM(ads_balance_usd) as total FROM users WHERE role = "developer"')
        ads_balance = cursor.fetchone()['total'] or 0
        
        cursor.execute('SELECT SUM(spent_usd) as total FROM advertisements')
        ads_spent = cursor.fetchone()['total'] or 0
        
        cursor.execute('SELECT COUNT(*) as count FROM orders WHERE DATE(created_at) = DATE("now")')
        today_orders = cursor.fetchone()['count']
        
        return {
            'total_apps': total_apps,
            'total_developers': total_developers,
            'total_users': total_users,
            'total_sales': total_sales,
            'total_downloads': total_downloads,
            'total_revenue_btc': total_revenue,
            'developers_balance_btc': developers_balance,
            'ads_balance_usd': ads_balance,
            'ads_spent_usd': ads_spent,
            'today_orders': today_orders
        }
    
    def get_developers_balance(self):
        """جلب أرصدة المطورين"""
        cursor = self.conn.cursor()
        cursor.execute('''
            SELECT id, username, email, bitcoin_address, 
                   balance_btc, ads_balance_usd, total_earned_btc, total_spent_ads_usd,
                   (SELECT COUNT(*) FROM apps WHERE developer_id = users.id) as apps_count,
                   (SELECT SUM(sales) FROM apps WHERE developer_id = users.id) as total_sales
            FROM users 
            WHERE role = "developer"
            ORDER BY balance_btc DESC
        ''')
        developers = [dict(row) for row in cursor.fetchall()]
        
        total_balance = sum(dev['balance_btc'] for dev in developers)
        total_ads_balance = sum(dev['ads_balance_usd'] for dev in developers)
        
        return {
            'developers': developers, 
            'total_balance': total_balance,
            'total_ads_balance': total_ads_balance
        }
    
    def get_all_users(self):
        """جلب جميع المستخدمين"""
        cursor = self.conn.cursor()
        cursor.execute('''
            SELECT id, username, email, role, balance_btc, ads_balance_usd, 
                   total_earned_btc, created_at, last_login,
                   (SELECT COUNT(*) FROM apps WHERE developer_id = users.id) as apps_count,
                   (SELECT COUNT(*) FROM orders WHERE user_id = users.id) as orders_count
            FROM users 
            ORDER BY created_at DESC
        ''')
        return [dict(row) for row in cursor.fetchall()]
    
    def get_all_orders(self):
        """جلب جميع الطلبات"""
        cursor = self.conn.cursor()
        cursor.execute('''
            SELECT o.*, u.username, a.name as app_name 
            FROM orders o 
            JOIN users u ON o.user_id = u.id 
            JOIN apps a ON o.app_id = a.id 
            ORDER BY o.created_at DESC
        ''')
        return [dict(row) for row in cursor.fetchall()]
    
    def reset_developers_balance(self):
        """تصفير أرصدة المطورين"""
        cursor = self.conn.cursor()
        cursor.execute('SELECT COUNT(*) as count FROM users WHERE role = "developer" AND balance_btc > 0')
        count = cursor.fetchone()['count']
        
        cursor.execute('UPDATE users SET balance_btc = 0 WHERE role = "developer"')
        self.conn.commit()
        return count

# ========== تهيئة المكونات ==========
bitcoin_payment = RealBitcoinPayment()
db = Database()

# ========== الـ Decorators ==========
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return jsonify({'success': False, 'error': 'يجب تسجيل الدخول أولاً'}), 401
        return f(*args, **kwargs)
    return decorated_function

def admin_required(f):
    @wraps(f)
    @login_required
    def decorated_function(*args, **kwargs):
        user = db.get_user(session['user_id'])
        if not user or user.get('role') != 'admin':
            return jsonify({'success': False, 'error': 'صلاحيات غير كافية'}), 403
        return f(*args, **kwargs)
    return decorated_function

def developer_required(f):
    @wraps(f)
    @login_required
    def decorated_function(*args, **kwargs):
        user = db.get_user(session['user_id'])
        if not user or user.get('role') not in ['developer', 'admin']:
            return jsonify({'success': False, 'error': 'يجب أن تكون مطوراً'}), 403
        return f(*args, **kwargs)
    return decorated_function

# ========== HTML Template كامل مع JavaScript ==========
HTML_TEMPLATE = '''<!DOCTYPE html>
<html dir="rtl" lang="ar">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{{ config.APP_NAME }}</title>
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
    <link href="https://fonts.googleapis.com/css2?family=Cairo:wght@300;400;600;700&display=swap" rel="stylesheet">
    <style>
        :root {
            /* الوضع العادي */
            --primary: {{ config.PRIMARY_COLOR }};
            --secondary: {{ config.SECONDARY_COLOR }};
            --accent: {{ config.ACCENT_COLOR }};
            --light-accent: {{ config.LIGHT_ACCENT }};
            --success: {{ config.SUCCESS_COLOR }};
            --warning: {{ config.WARNING_COLOR }};
            --danger: {{ config.DANGER_COLOR }};
            --light: {{ config.LIGHT_COLOR }};
            --dark: {{ config.DARK_COLOR }};
            
            /* الوضع الليلي */
            --night-primary: {{ config.NIGHT_PRIMARY }};
            --night-secondary: {{ config.NIGHT_SECONDARY }};
            --night-accent: {{ config.NIGHT_ACCENT }};
            --night-light: {{ config.NIGHT_LIGHT }};
        }
        
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
            font-family: 'Cairo', sans-serif;
            transition: background-color 0.3s, color 0.3s, border-color 0.3s;
        }
        
        body {
            background: linear-gradient(135deg, var(--primary) 0%, var(--dark) 100%);
            min-height: 100vh;
            color: var(--light);
            padding: 0;
        }
        
        body.night-mode {
            background: linear-gradient(135deg, var(--night-primary) 0%, #000000 100%);
            color: var(--night-light);
        }
        
        .app-container {
            max-width: 1400px;
            margin: 0 auto;
            padding: 20px;
        }
        
        /* Header */
        .header {
            background: var(--secondary);
            border-radius: 15px;
            padding: 20px 30px;
            margin-bottom: 30px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            box-shadow: 0 10px 30px rgba(0,0,0,0.3);
            flex-wrap: wrap;
            gap: 20px;
        }
        
        .night-mode .header {
            background: var(--night-secondary);
        }
        
        .logo {
            display: flex;
            align-items: center;
            gap: 15px;
        }
        
        .logo-icon {
            font-size: 2.5rem;
            color: var(--light-accent);
        }
        
        .logo-text {
            font-size: 1.8rem;
            font-weight: 700;
            background: linear-gradient(45deg, var(--light-accent), var(--accent));
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
        }
        
        .nav-menu {
            display: flex;
            gap: 15px;
            flex-wrap: wrap;
            justify-content: center;
        }
        
        .nav-btn {
            padding: 10px 20px;
            background: var(--accent);
            color: white;
            border: none;
            border-radius: 8px;
            font-weight: 600;
            cursor: pointer;
            transition: all 0.3s;
            display: flex;
            align-items: center;
            gap: 8px;
        }
        
        .nav-btn:hover {
            transform: translateY(-2px);
            box-shadow: 0 5px 15px rgba(0,0,0,0.3);
        }
        
        .btn-success {
            background: var(--success);
        }
        
        .btn-warning {
            background: var(--warning);
            color: #000;
        }
        
        .btn-danger {
            background: var(--danger);
        }
        
        .btn-info {
            background: var(--light-accent);
        }
        
        /* Main Content */
        .main-content {
            display: grid;
            grid-template-columns: 250px 1fr;
            gap: 25px;
            min-height: 70vh;
        }
        
        @media (max-width: 1024px) {
            .main-content {
                grid-template-columns: 1fr;
            }
            
            .sidebar {
                display: none;
            }
        }
        
        /* Sidebar */
        .sidebar {
            background: var(--secondary);
            border-radius: 15px;
            padding: 25px;
            height: fit-content;
            box-shadow: 0 8px 25px rgba(0,0,0,0.2);
        }
        
        .night-mode .sidebar {
            background: var(--night-secondary);
        }
        
        .sidebar h3 {
            color: var(--light-accent);
            margin-bottom: 20px;
            padding-bottom: 10px;
            border-bottom: 2px solid var(--accent);
        }
        
        .sidebar-menu {
            display: flex;
            flex-direction: column;
            gap: 10px;
        }
        
        .sidebar-btn {
            padding: 12px 15px;
            background: var(--primary);
            color: var(--light);
            border: none;
            border-radius: 8px;
            text-align: right;
            cursor: pointer;
            transition: all 0.3s;
            display: flex;
            align-items: center;
            gap: 10px;
        }
        
        .night-mode .sidebar-btn {
            background: var(--night-primary);
            color: var(--night-light);
        }
        
        .sidebar-btn:hover {
            background: var(--accent);
            transform: translateX(-5px);
        }
        
        /* Content Area */
        .content-area {
            background: var(--secondary);
            border-radius: 15px;
            padding: 30px;
            box-shadow: 0 8px 25px rgba(0,0,0,0.2);
            min-height: 600px;
        }
        
        .night-mode .content-area {
            background: var(--night-secondary);
        }
        
        /* Sections */
        .section {
            display: none;
            animation: fadeIn 0.5s ease;
        }
        
        .section.active {
            display: block;
        }
        
        @keyframes fadeIn {
            from { opacity: 0; transform: translateY(20px); }
            to { opacity: 1; transform: translateY(0); }
        }
        
        /* Cards */
        .card {
            background: var(--primary);
            border-radius: 12px;
            padding: 20px;
            margin-bottom: 20px;
            border: 1px solid rgba(255,255,255,0.1);
        }
        
        .night-mode .card {
            background: var(--night-primary);
            border-color: rgba(255,255,255,0.05);
        }
        
        /* Bitcoin Price Card */
        .bitcoin-price-card {
            background: linear-gradient(45deg, var(--accent), var(--light-accent));
            color: white;
            padding: 20px;
            border-radius: 12px;
            text-align: center;
            margin-bottom: 25px;
            box-shadow: 0 10px 20px rgba(0,0,0,0.2);
        }
        
        /* Apps Grid */
        .apps-grid {
            display: grid;
            grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
            gap: 20px;
            margin-top: 25px;
        }
        
        @media (max-width: 768px) {
            .apps-grid {
                grid-template-columns: 1fr;
            }
        }
        
        .app-card {
            background: var(--primary);
            border-radius: 12px;
            overflow: hidden;
            transition: all 0.3s;
            border: 2px solid transparent;
        }
        
        .night-mode .app-card {
            background: var(--night-primary);
        }
        
        .app-card:hover {
            transform: translateY(-5px);
            border-color: var(--light-accent);
            box-shadow: 0 15px 35px rgba(0,0,0,0.4);
        }
        
        .app-image {
            height: 160px;
            background: linear-gradient(45deg, var(--accent), var(--primary));
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 3rem;
            color: white;
        }
        
        .app-content {
            padding: 20px;
        }
        
        .app-title {
            font-size: 1.3rem;
            margin-bottom: 10px;
            color: var(--light);
        }
        
        .night-mode .app-title {
            color: var(--night-light);
        }
        
        .app-price {
            font-size: 1.5rem;
            color: var(--warning);
            font-weight: 700;
        }
        
        .app-description {
            color: var(--light-accent);
            margin: 10px 0;
            font-size: 0.9rem;
            line-height: 1.5;
        }
        
        .app-developer {
            color: var(--light);
            font-size: 0.9rem;
            margin-bottom: 15px;
        }
        
        /* Forms */
        .form-container {
            max-width: 500px;
            margin: 0 auto;
        }
        
        .form-group {
            margin-bottom: 20px;
        }
        
        .form-label {
            display: block;
            margin-bottom: 8px;
            color: var(--light);
            font-weight: 600;
        }
        
        .night-mode .form-label {
            color: var(--night-light);
        }
        
        .form-input {
            width: 100%;
            padding: 12px 15px;
            border: 2px solid var(--accent);
            border-radius: 8px;
            background: var(--primary);
            color: var(--light);
            font-size: 1rem;
        }
        
        .night-mode .form-input {
            background: var(--night-primary);
            color: var(--night-light);
            border-color: var(--night-accent);
        }
        
        .form-input:focus {
            outline: none;
            border-color: var(--light-accent);
        }
        
        /* Buttons */
        .btn {
            padding: 12px 24px;
            border: none;
            border-radius: 8px;
            font-weight: 600;
            cursor: pointer;
            transition: all 0.3s;
            display: inline-flex;
            align-items: center;
            gap: 8px;
        }
        
        .btn:hover {
            transform: translateY(-2px);
            box-shadow: 0 5px 15px rgba(0,0,0,0.3);
        }
        
        .btn-block {
            width: 100%;
            justify-content: center;
        }
        
        /* Tables */
        .table-container {
            overflow-x: auto;
            margin: 20px 0;
            border-radius: 8px;
            background: var(--primary);
        }
        
        .night-mode .table-container {
            background: var(--night-primary);
        }
        
        table {
            width: 100%;
            border-collapse: collapse;
            min-width: 600px;
        }
        
        th, td {
            padding: 12px 15px;
            text-align: right;
            border-bottom: 1px solid rgba(255,255,255,0.1);
        }
        
        th {
            background: var(--accent);
            color: white;
            font-weight: 600;
            position: sticky;
            top: 0;
        }
        
        .night-mode th {
            background: var(--night-accent);
        }
        
        tr:hover {
            background: rgba(255,255,255,0.05);
        }
        
        /* Badges */
        .badge {
            display: inline-block;
            padding: 4px 10px;
            border-radius: 20px;
            font-size: 0.8rem;
            font-weight: bold;
        }
        
        .badge-admin {
            background: linear-gradient(45deg, var(--danger), #ff6b6b);
            color: white;
        }
        
        .badge-developer {
            background: linear-gradient(45deg, var(--success), #4ecdc4);
            color: white;
        }
        
        .badge-user {
            background: linear-gradient(45deg, var(--accent), var(--light-accent));
            color: white;
        }
        
        .badge-success {
            background: var(--success);
            color: white;
        }
        
        .badge-warning {
            background: var(--warning);
            color: black;
        }
        
        .badge-danger {
            background: var(--danger);
            color: white;
        }
        
        /* Stats Cards */
        .stats-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 20px;
            margin: 30px 0;
        }
        
        .stat-card {
            background: var(--primary);
            padding: 20px;
            border-radius: 10px;
            text-align: center;
            border: 1px solid rgba(255,255,255,0.1);
        }
        
        .night-mode .stat-card {
            background: var(--night-primary);
        }
        
        .stat-icon {
            font-size: 2.5rem;
            color: var(--light-accent);
            margin-bottom: 10px;
        }
        
        .stat-value {
            font-size: 1.8rem;
            font-weight: 700;
            margin: 10px 0;
        }
        
        .stat-label {
            color: var(--light-accent);
            font-size: 0.9rem;
        }
        
        /* Modals */
        .modal {
            display: none;
            position: fixed;
            top: 0;
            left: 0;
            width: 100%;
            height: 100%;
            background: rgba(0,0,0,0.8);
            z-index: 1000;
            align-items: center;
            justify-content: center;
            padding: 20px;
        }
        
        .modal.active {
            display: flex;
        }
        
        .modal-content {
            background: var(--secondary);
            border-radius: 15px;
            padding: 30px;
            max-width: 500px;
            width: 100%;
            max-height: 90vh;
            overflow-y: auto;
            position: relative;
        }
        
        .night-mode .modal-content {
            background: var(--night-secondary);
        }
        
        .modal-header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 20px;
        }
        
        .modal-title {
            color: var(--light-accent);
            font-size: 1.5rem;
        }
        
        .modal-close {
            background: none;
            border: none;
            color: var(--light);
            font-size: 1.5rem;
            cursor: pointer;
            padding: 5px;
        }
        
        /* Payment QR */
        .payment-qr {
            text-align: center;
            margin: 20px 0;
        }
        
        .payment-qr img {
            background: white;
            padding: 10px;
            border-radius: 10px;
            max-width: 200px;
        }
        
        .wallet-address {
            background: var(--primary);
            padding: 15px;
            border-radius: 8px;
            font-family: monospace;
            word-break: break-all;
            margin: 15px 0;
            border: 2px dashed var(--accent);
        }
        
        .night-mode .wallet-address {
            background: var(--night-primary);
            border-color: var(--night-accent);
        }
        
        /* Payment Status */
        .payment-status {
            padding: 15px;
            border-radius: 8px;
            margin: 15px 0;
            text-align: center;
            font-weight: 600;
            border: 2px solid;
        }
        
        .status-pending {
            background: rgba(233, 196, 106, 0.2);
            color: var(--warning);
            border-color: var(--warning);
        }
        
        .status-confirmed {
            background: rgba(42, 157, 143, 0.2);
            color: var(--success);
            border-color: var(--success);
        }
        
        .status-waiting {
            background: rgba(65, 90, 119, 0.2);
            color: var(--light-accent);
            border-color: var(--light-accent);
        }
        
        /* Mode Toggle */
        .mode-toggle {
            background: none;
            border: 2px solid var(--light-accent);
            color: var(--light);
            border-radius: 50%;
            width: 40px;
            height: 40px;
            display: flex;
            align-items: center;
            justify-content: center;
            cursor: pointer;
            font-size: 1.2rem;
        }
        
        .night-mode .mode-toggle {
            border-color: var(--night-light);
            color: var(--night-light);
        }
        
        /* Profile */
        .profile-header {
            display: flex;
            align-items: center;
            gap: 20px;
            margin-bottom: 30px;
            padding-bottom: 20px;
            border-bottom: 2px solid var(--accent);
        }
        
        .profile-avatar {
            width: 100px;
            height: 100px;
            border-radius: 50%;
            background: linear-gradient(45deg, var(--accent), var(--light-accent));
            display: flex;
            align-items: center;
            justify-content: center;
            color: white;
            font-size: 2.5rem;
            font-weight: bold;
        }
        
        .profile-info h2 {
            color: var(--light-accent);
            margin-bottom: 5px;
        }
        
        /* Tabs */
        .tabs {
            display: flex;
            gap: 10px;
            margin-bottom: 20px;
            border-bottom: 2px solid var(--accent);
            padding-bottom: 10px;
            flex-wrap: wrap;
        }
        
        .tab-btn {
            padding: 10px 20px;
            background: none;
            border: none;
            color: var(--light);
            cursor: pointer;
            font-weight: 600;
            border-radius: 8px 8px 0 0;
            transition: all 0.3s;
        }
        
        .night-mode .tab-btn {
            color: var(--night-light);
        }
        
        .tab-btn:hover {
            background: rgba(255,255,255,0.1);
        }
        
        .tab-btn.active {
            background: var(--accent);
            color: white;
        }
        
        .night-mode .tab-btn.active {
            background: var(--night-accent);
        }
        
        /* Alerts */
        .alert {
            padding: 15px;
            border-radius: 8px;
            margin: 15px 0;
            display: flex;
            align-items: center;
            gap: 10px;
        }
        
        .alert-success {
            background: rgba(42, 157, 143, 0.2);
            color: var(--success);
            border: 1px solid var(--success);
        }
        
        .alert-error {
            background: rgba(230, 57, 70, 0.2);
            color: var(--danger);
            border: 1px solid var(--danger);
        }
        
        .alert-warning {
            background: rgba(233, 196, 106, 0.2);
            color: var(--warning);
            border: 1px solid var(--warning);
        }
        
        .alert-info {
            background: rgba(65, 90, 119, 0.2);
            color: var(--light-accent);
            border: 1px solid var(--light-accent);
        }
        
        /* Loading */
        .loading {
            text-align: center;
            padding: 40px;
            color: var(--light-accent);
        }
        
        .loading-spinner {
            border: 4px solid rgba(255,255,255,0.1);
            border-left-color: var(--light-accent);
            border-radius: 50%;
            width: 40px;
            height: 40px;
            animation: spin 1s linear infinite;
            margin: 0 auto 20px;
        }
        
        @keyframes spin {
            to { transform: rotate(360deg); }
        }
        
        /* Empty State */
        .empty-state {
            text-align: center;
            padding: 60px 20px;
            color: var(--light-accent);
        }
        
        .empty-state i {
            font-size: 4rem;
            margin-bottom: 20px;
            opacity: 0.5;
        }
        
        /* Responsive */
        @media (max-width: 768px) {
            .header {
                flex-direction: column;
                text-align: center;
                gap: 15px;
            }
            
            .logo {
                justify-content: center;
            }
            
            .nav-menu {
                width: 100%;
                justify-content: center;
            }
            
            .content-area {
                padding: 20px;
            }
            
            .modal-content {
                padding: 20px;
            }
        }
        
        /* Utilities */
        .text-center {
            text-align: center;
        }
        
        .text-right {
            text-align: right;
        }
        
        .mt-20 {
            margin-top: 20px;
        }
        
        .mb-20 {
            margin-bottom: 20px;
        }
        
        .p-20 {
            padding: 20px;
        }
        
        .d-flex {
            display: flex;
        }
        
        .align-center {
            align-items: center;
        }
        
        .justify-between {
            justify-content: space-between;
        }
        
        .gap-10 {
            gap: 10px;
        }
        
        .w-100 {
            width: 100%;
        }
    </style>
</head>
<body>
    <div class="app-container">
        <!-- Header -->
        <header class="header">
            <div class="logo">
                <div class="logo-icon">
                    <i class="fas fa-rocket"></i>
                </div>
                <div class="logo-text">{{ config.APP_NAME }}</div>
            </div>
            
            <nav class="nav-menu">
                <button class="nav-btn" onclick="showSection('home')">
                    <i class="fas fa-home"></i> الرئيسية
                </button>
                <button class="nav-btn" onclick="showSection('store')">
                    <i class="fas fa-shopping-cart"></i> المتجر
                </button>
                
                <!-- Conditional Buttons -->
                <button class="nav-btn" onclick="showSection('profile')" id="profile-btn" style="display: none;">
                    <i class="fas fa-user"></i> الملف الشخصي
                </button>
                
                <button class="nav-btn btn-warning" onclick="showSection('developer')" id="developer-btn" style="display: none;">
                    <i class="fas fa-code"></i> لوحة المطور
                </button>
                
                <button class="nav-btn btn-danger" onclick="showSection('admin')" id="admin-btn" style="display: none;">
                    <i class="fas fa-crown"></i> لوحة الإدمن
                </button>
                
                <!-- Auth Buttons -->
                <button class="nav-btn" onclick="showSection('login')" id="login-btn">
                    <i class="fas fa-sign-in-alt"></i> تسجيل الدخول
                </button>
                
                <button class="nav-btn btn-success" onclick="showSection('register')" id="register-btn">
                    <i class="fas fa-user-plus"></i> إنشاء حساب
                </button>
                
                <button class="nav-btn btn-danger" onclick="logout()" id="logout-btn" style="display: none;">
                    <i class="fas fa-sign-out-alt"></i> تسجيل الخروج
                </button>
                
                <!-- Mode Toggle -->
                <button class="mode-toggle" onclick="toggleNightMode()" id="mode-toggle">
                    <i class="fas fa-moon"></i>
                </button>
            </nav>
        </header>
        
        <!-- Bitcoin Price -->
        <div class="bitcoin-price-card" id="bitcoin-price-card">
            <div class="d-flex align-center justify-between">
                <div>
                    <h3 style="margin-bottom: 5px;"><i class="fab fa-bitcoin"></i> سعر Bitcoin</h3>
                    <div style="font-size: 2rem; font-weight: 700;" id="btc-price">${{ '%.2f'|format(bitcoin_payment.btc_price) }}</div>
                </div>
                <div style="text-align: left;">
                    <div style="font-size: 0.9rem; margin-bottom: 5px;">💰 محفظة المتجر:</div>
                    <div style="font-family: monospace; font-size: 0.8rem;" id="store-wallet">{{ config.STORE_BITCOIN_ADDRESS }}</div>
                </div>
            </div>
        </div>
        
        <!-- Main Content -->
        <div class="main-content">
            <!-- Sidebar -->
            <div class="sidebar">
                <h3><i class="fas fa-bars"></i> القائمة</h3>
                <div class="sidebar-menu">
                    <button class="sidebar-btn" onclick="showSection('home')">
                        <i class="fas fa-home"></i> الرئيسية
                    </button>
                    <button class="sidebar-btn" onclick="showSection('store')">
                        <i class="fas fa-shopping-cart"></i> المتجر
                    </button>
                    <button class="sidebar-btn" onclick="showSection('apps')" id="sidebar-apps-btn" style="display: none;">
                        <i class="fas fa-box"></i> تطبيقاتي
                    </button>
                    <button class="sidebar-btn" onclick="showSection('orders')" id="sidebar-orders-btn" style="display: none;">
                        <i class="fas fa-receipt"></i> طلباتي
                    </button>
                    <button class="sidebar-btn" onclick="showSection('notifications')" id="sidebar-notifications-btn" style="display: none;">
                        <i class="fas fa-bell"></i> الإشعارات
                    </button>
                    <button class="sidebar-btn" onclick="showSection('ads')" id="sidebar-ads-btn" style="display: none;">
                        <i class="fas fa-bullhorn"></i> الإعلانات
                    </button>
                    <button class="sidebar-btn" onclick="showSection('developer_stats')" id="sidebar-stats-btn" style="display: none;">
                        <i class="fas fa-chart-bar"></i> الإحصائيات
                    </button>
                    <button class="sidebar-btn" onclick="showSection('admin_stats')" id="sidebar-admin-btn" style="display: none;">
                        <i class="fas fa-crown"></i> لوحة التحكم
                    </button>
                </div>
            </div>
            
            <!-- Content Area -->
            <div class="content-area">
                <!-- Home Section -->
                <div id="home-section" class="section active">
                    <h1>مرحباً بك في {{ config.APP_NAME }}</h1>
                    <p style="color: var(--light-accent); margin: 20px 0;">منصة التطبيقات العربية الأولى التي تدعم الدفع بالبتكوين</p>
                    
                    <div class="stats-grid">
                        <div class="stat-card">
                            <div class="stat-icon"><i class="fas fa-box"></i></div>
                            <div class="stat-value" id="total-apps">0</div>
                            <div class="stat-label">تطبيق</div>
                        </div>
                        <div class="stat-card">
                            <div class="stat-icon"><i class="fas fa-users"></i></div>
                            <div class="stat-value" id="total-users">0</div>
                            <div class="stat-label">مستخدم</div>
                        </div>
                        <div class="stat-card">
                            <div class="stat-icon"><i class="fas fa-download"></i></div>
                            <div class="stat-value" id="total-downloads">0</div>
                            <div class="stat-label">تحميل</div>
                        </div>
                        <div class="stat-card">
                            <div class="stat-icon"><i class="fas fa-shopping-cart"></i></div>
                            <div class="stat-value" id="total-sales">0</div>
                            <div class="stat-label">بيع</div>
                        </div>
                    </div>
                    
                    <div class="card mt-20">
                        <h3><i class="fas fa-bolt"></i> مميزات المنصة</h3>
                        <ul style="margin: 15px 0 0 20px; color: var(--light-accent);">
                            <li style="margin-bottom: 10px;">✅ دفع آمن بالبتكوين</li>
                            <li style="margin-bottom: 10px;">✅ نظام عمولة 10% فقط</li>
                            <li style="margin-bottom: 10px;">✅ لوحة مطورين متكاملة</li>
                            <li style="margin-bottom: 10px;">✅ نظام إعلانات مدفوع</li>
                            <li style="margin-bottom: 10px;">✅ واجهة عربية احترافية</li>
                            <li style="margin-bottom: 10px;">✅ دعم فني متكامل</li>
                        </ul>
                    </div>
                </div>
                
                <!-- Store Section -->
                <div id="store-section" class="section">
                    <h1><i class="fas fa-shopping-cart"></i> متجر التطبيقات</h1>
                    
                    <div class="card mt-20">
                        <div class="d-flex align-center justify-between">
                            <div>
                                <input type="text" id="store-search" class="form-input" placeholder="🔍 ابحث عن تطبيق..." style="width: 300px;">
                            </div>
                            <div>
                                <select id="store-category" class="form-input" style="width: 200px;">
                                    <option value="الكل">جميع الفئات</option>
                                    <option value="أدوات">أدوات</option>
                                    <option value="ألعاب">ألعاب</option>
                                    <option value="تعليمي">تعليمي</option>
                                    <option value="تطوير">تطوير</option>
                                    <option value="أمني">أمني</option>
                                </select>
                            </div>
                        </div>
                    </div>
                    
                    <div id="apps-container" class="apps-grid mt-20">
                        <!-- Apps will be loaded here -->
                    </div>
                    
                    <div id="store-loading" class="loading">
                        <div class="loading-spinner"></div>
                        <p>جاري تحميل التطبيقات...</p>
                    </div>
                    
                    <div id="store-empty" class="empty-state" style="display: none;">
                        <i class="fas fa-box-open"></i>
                        <h3>لا توجد تطبيقات</h3>
                        <p>لم يتم إضافة أي تطبيقات بعد.</p>
                    </div>
                </div>
                
                <!-- Login Section -->
                <div id="login-section" class="section">
                    <h1><i class="fas fa-sign-in-alt"></i> تسجيل الدخول</h1>
                    
                    <div class="form-container">
                        <div class="alert" id="login-alert" style="display: none;"></div>
                        
                        <form id="login-form">
                            <div class="form-group">
                                <label class="form-label">اسم المستخدم أو البريد الإلكتروني</label>
                                <input type="text" class="form-input" id="login-username" required>
                            </div>
                            
                            <div class="form-group">
                                <label class="form-label">كلمة المرور</label>
                                <input type="password" class="form-input" id="login-password" required>
                            </div>
                            
                            <button type="submit" class="btn btn-success btn-block">
                                <i class="fas fa-sign-in-alt"></i> تسجيل الدخول
                            </button>
                        </form>
                        
                        <div class="text-center mt-20">
                            <p>ليس لديك حساب؟ <a href="#" onclick="showSection('register')" style="color: var(--light-accent);">سجل الآن</a></p>
                        </div>
                    </div>
                </div>
                
                <!-- Register Section -->
                <div id="register-section" class="section">
                    <h1><i class="fas fa-user-plus"></i> إنشاء حساب جديد</h1>
                    
                    <div class="form-container">
                        <div class="alert" id="register-alert" style="display: none;"></div>
                        
                        <form id="register-form">
                            <div class="form-group">
                                <label class="form-label">اسم المستخدم</label>
                                <input type="text" class="form-input" id="register-username" required>
                                <small style="color: var(--light-accent);">بين 3 و30 حرفاً، أحرف إنجليزية وأرقام و _ فقط</small>
                            </div>
                            
                            <div class="form-group">
                                <label class="form-label">البريد الإلكتروني</label>
                                <input type="email" class="form-input" id="register-email" required>
                            </div>
                            
                            <div class="form-group">
                                <label class="form-label">الاسم الكامل</label>
                                <input type="text" class="form-input" id="register-fullname">
                            </div>
                            
                            <div class="form-group">
                                <label class="form-label">كلمة المرور</label>
                                <input type="password" class="form-input" id="register-password" required>
                                <small style="color: var(--light-accent);">6 أحرف على الأقل</small>
                            </div>
                            
                            <div class="form-group">
                                <label class="form-label">تأكيد كلمة المرور</label>
                                <input type="password" class="form-input" id="register-password-confirm" required>
                            </div>
                            
                            <div class="form-group">
                                <label class="form-label">عنوان Bitcoin (اختياري)</label>
                                <input type="text" class="form-input" id="register-bitcoin" placeholder="لتلقي المدفوعات">
                                <small style="color: var(--light-accent);">يمكنك إضافته لاحقاً</small>
                            </div>
                            
                            <button type="submit" class="btn btn-success btn-block">
                                <i class="fas fa-user-plus"></i> إنشاء حساب
                            </button>
                        </form>
                        
                        <div class="text-center mt-20">
                            <p>لديك حساب بالفعل؟ <a href="#" onclick="showSection('login')" style="color: var(--light-accent);">سجل الدخول</a></p>
                        </div>
                    </div>
                </div>
                
                <!-- Profile Section -->
                <div id="profile-section" class="section">
                    <div id="profile-content">
                        <!-- Profile will be loaded here -->
                    </div>
                </div>
                
                <!-- Developer Section -->
                <div id="developer-section" class="section">
                    <div id="developer-content">
                        <!-- Developer panel will be loaded here -->
                    </div>
                </div>
                
                <!-- Admin Section -->
                <div id="admin-section" class="section">
                    <div id="admin-content">
                        <!-- Admin panel will be loaded here -->
                    </div>
                </div>
            </div>
        </div>
        
        <!-- Payment Modal -->
        <div class="modal" id="payment-modal">
            <div class="modal-content">
                <div class="modal-header">
                    <h3 class="modal-title"><i class="fab fa-bitcoin"></i> دفع بالبتكوين</h3>
                    <button class="modal-close" onclick="closeModal()">&times;</button>
                </div>
                
                <div id="payment-content">
                    <!-- Payment content will be loaded here -->
                </div>
            </div>
        </div>
        
        <!-- App Details Modal -->
        <div class="modal" id="app-modal">
            <div class="modal-content">
                <div class="modal-header">
                    <h3 class="modal-title" id="app-modal-title"></h3>
                    <button class="modal-close" onclick="closeAppModal()">&times;</button>
                </div>
                
                <div id="app-modal-content">
                    <!-- App details will be loaded here -->
                </div>
            </div>
        </div>
    </div>
    
    <script>
        // Global Variables
        let currentUser = null;
        let currentSection = 'home';
        let isNightMode = localStorage.getItem('nightMode') === 'true';
        
        // Initialize
        document.addEventListener('DOMContentLoaded', function() {
            // Apply night mode
            if (isNightMode) {
                document.body.classList.add('night-mode');
                document.getElementById('mode-toggle').innerHTML = '<i class="fas fa-sun"></i>';
            }
            
            // Check login status
            checkLoginStatus();
            
            // Load home stats
            loadStats();
            
            // Load store apps
            loadStoreApps();
            
            // Setup event listeners
            setupEventListeners();
        });
        
        // Setup event listeners
        function setupEventListeners() {
            // Login form
            document.getElementById('login-form').addEventListener('submit', function(e) {
                e.preventDefault();
                login();
            });
            
            // Register form
            document.getElementById('register-form').addEventListener('submit', function(e) {
                e.preventDefault();
                register();
            });
            
            // Store search
            document.getElementById('store-search').addEventListener('input', function() {
                loadStoreApps();
            });
            
            // Store category
            document.getElementById('store-category').addEventListener('change', function() {
                loadStoreApps();
            });
        }
        
        // Toggle night mode
        function toggleNightMode() {
            isNightMode = !isNightMode;
            document.body.classList.toggle('night-mode');
            
            if (isNightMode) {
                document.getElementById('mode-toggle').innerHTML = '<i class="fas fa-sun"></i>';
                localStorage.setItem('nightMode', 'true');
            } else {
                document.getElementById('mode-toggle').innerHTML = '<i class="fas fa-moon"></i>';
                localStorage.setItem('nightMode', 'false');
            }
        }
        
        // Show section
        function showSection(sectionId) {
            // Hide all sections
            document.querySelectorAll('.section').forEach(section => {
                section.classList.remove('active');
            });
            
            // Show selected section
            document.getElementById(sectionId + '-section').classList.add('active');
            currentSection = sectionId;
            
            // Load section content if needed
            if (sectionId === 'profile' && currentUser) {
                loadProfile();
            } else if (sectionId === 'developer' && currentUser) {
                loadDeveloperPanel();
            } else if (sectionId === 'admin' && currentUser) {
                loadAdminPanel();
            } else if (sectionId === 'store') {
                loadStoreApps();
            }
        }
        
        // Check login status
        async function checkLoginStatus() {
            try {
                const response = await fetch('/api/user/me');
                if (response.ok) {
                    const data = await response.json();
                    if (data.success) {
                        currentUser = data.user;
                        updateUIForLoggedInUser();
                    } else {
                        updateUIForGuest();
                    }
                } else {
                    updateUIForGuest();
                }
            } catch (error) {
                console.error('Error checking login status:', error);
                updateUIForGuest();
            }
        }
        
        // Update UI for logged in user
        function updateUIForLoggedInUser() {
            // Show/hide buttons
            document.getElementById('login-btn').style.display = 'none';
            document.getElementById('register-btn').style.display = 'none';
            document.getElementById('logout-btn').style.display = 'flex';
            document.getElementById('profile-btn').style.display = 'flex';
            
            // Show sidebar buttons
            document.getElementById('sidebar-apps-btn').style.display = 'flex';
            document.getElementById('sidebar-orders-btn').style.display = 'flex';
            document.getElementById('sidebar-notifications-btn').style.display = 'flex';
            document.getElementById('sidebar-ads-btn').style.display = 'flex';
            
            // Show developer button if user is developer or admin
            if (currentUser.role === 'developer' || currentUser.role === 'admin') {
                document.getElementById('developer-btn').style.display = 'flex';
                document.getElementById('sidebar-stats-btn').style.display = 'flex';
            }
            
            // Show admin button if user is admin
            if (currentUser.role === 'admin') {
                document.getElementById('admin-btn').style.display = 'flex';
                document.getElementById('sidebar-admin-btn').style.display = 'flex';
            }
        }
        
        // Update UI for guest
        function updateUIForGuest() {
            // Show/hide buttons
            document.getElementById('login-btn').style.display = 'flex';
            document.getElementById('register-btn').style.display = 'flex';
            document.getElementById('logout-btn').style.display = 'none';
            document.getElementById('profile-btn').style.display = 'none';
            document.getElementById('developer-btn').style.display = 'none';
            document.getElementById('admin-btn').style.display = 'none';
            
            // Hide sidebar buttons
            document.getElementById('sidebar-apps-btn').style.display = 'none';
            document.getElementById('sidebar-orders-btn').style.display = 'none';
            document.getElementById('sidebar-notifications-btn').style.display = 'none';
            document.getElementById('sidebar-ads-btn').style.display = 'none';
            document.getElementById('sidebar-stats-btn').style.display = 'none';
            document.getElementById('sidebar-admin-btn').style.display = 'none';
        }
        
        // Login function
        async function login() {
            const username = document.getElementById('login-username').value;
            const password = document.getElementById('login-password').value;
            const alertDiv = document.getElementById('login-alert');
            
            alertDiv.style.display = 'none';
            
            try {
                const response = await fetch('/api/user/login', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ username, password })
                });
                
                const data = await response.json();
                
                if (data.success) {
                    showAlert('تم تسجيل الدخول بنجاح', 'success', alertDiv);
                    currentUser = data.user;
                    
                    // Update UI
                    updateUIForLoggedInUser();
                    
                    // Clear form
                    document.getElementById('login-form').reset();
                    
                    // Show home section
                    setTimeout(() => {
                        showSection('home');
                        loadStats();
                    }, 1000);
                    
                } else {
                    showAlert(data.error || 'فشل تسجيل الدخول', 'error', alertDiv);
                }
            } catch (error) {
                showAlert('حدث خطأ في الاتصال', 'error', alertDiv);
                console.error('Login error:', error);
            }
        }
        
        // Register function
        async function register() {
            const username = document.getElementById('register-username').value;
            const email = document.getElementById('register-email').value;
            const fullname = document.getElementById('register-fullname').value;
            const password = document.getElementById('register-password').value;
            const passwordConfirm = document.getElementById('register-password-confirm').value;
            const bitcoin = document.getElementById('register-bitcoin').value;
            const alertDiv = document.getElementById('register-alert');
            
            alertDiv.style.display = 'none';
            
            // Validate passwords match
            if (password !== passwordConfirm) {
                showAlert('كلمات المرور غير متطابقة', 'error', alertDiv);
                return;
            }
            
            try {
                const response = await fetch('/api/user/register', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({
                        username,
                        email,
                        full_name: fullname,
                        password,
                        bitcoin_address: bitcoin
                    })
                });
                
                const data = await response.json();
                
                if (data.success) {
                    showAlert('تم إنشاء الحساب بنجاح، يمكنك تسجيل الدخول الآن', 'success', alertDiv);
                    
                    // Clear form
                    document.getElementById('register-form').reset();
                    
                    // Switch to login
                    setTimeout(() => {
                        showSection('login');
                    }, 1500);
                    
                } else {
                    showAlert(data.error || 'فشل إنشاء الحساب', 'error', alertDiv);
                }
            } catch (error) {
                showAlert('حدث خطأ في الاتصال', 'error', alertDiv);
                console.error('Register error:', error);
            }
        }
        
        // Logout function
        async function logout() {
            try {
                const response = await fetch('/api/user/logout', {
                    method: 'POST'
                });
                
                const data = await response.json();
                
                if (data.success) {
                    currentUser = null;
                    updateUIForGuest();
                    showSection('home');
                    loadStats();
                    loadStoreApps();
                }
            } catch (error) {
                console.error('Logout error:', error);
            }
        }
        
        // Load stats
        async function loadStats() {
            try {
                const response = await fetch('/api/stats');
                if (response.ok) {
                    const data = await response.json();
                    if (data.success) {
                        document.getElementById('total-apps').textContent = data.stats.total_apps;
                        document.getElementById('total-users').textContent = data.stats.total_users;
                        document.getElementById('total-downloads').textContent = data.stats.total_downloads;
                        document.getElementById('total-sales').textContent = data.stats.total_sales;
                    }
                }
            } catch (error) {
                console.error('Error loading stats:', error);
            }
        }
        
        // Load store apps
        async function loadStoreApps() {
            const search = document.getElementById('store-search').value;
            const category = document.getElementById('store-category').value;
            
            // Show loading
            document.getElementById('apps-container').innerHTML = '';
            document.getElementById('store-loading').style.display = 'block';
            document.getElementById('store-empty').style.display = 'none';
            
            try {
                let url = '/api/apps?featured=false';
                if (category !== 'الكل') {
                    url += `&category=${encodeURIComponent(category)}`;
                }
                if (search) {
                    url += `&search=${encodeURIComponent(search)}`;
                }
                
                const response = await fetch(url);
                const data = await response.json();
                
                document.getElementById('store-loading').style.display = 'none';
                
                if (data.success && data.apps.length > 0) {
                    const appsContainer = document.getElementById('apps-container');
                    appsContainer.innerHTML = '';
                    
                    data.apps.forEach(app => {
                        const appCard = createAppCard(app);
                        appsContainer.appendChild(appCard);
                    });
                } else {
                    document.getElementById('store-empty').style.display = 'block';
                }
            } catch (error) {
                console.error('Error loading apps:', error);
                document.getElementById('store-loading').style.display = 'none';
                document.getElementById('store-empty').style.display = 'block';
            }
        }
        
        // Create app card
        function createAppCard(app) {
            const card = document.createElement('div');
            card.className = 'app-card';
            card.onclick = () => showAppDetails(app.id);
            
            card.innerHTML = `
                <div class="app-image">
                    <i class="fas fa-box"></i>
                </div>
                <div class="app-content">
                    <h3 class="app-title">${app.name}</h3>
                    <div class="app-price">${app.price_btc} BTC</div>
                    <p class="app-description">${app.description.substring(0, 100)}${app.description.length > 100 ? '...' : ''}</p>
                    <div class="app-developer">
                        <i class="fas fa-user"></i> ${app.developer_name}
                    </div>
                    <div class="d-flex justify-between align-center mt-20">
                        <span class="badge">${app.category}</span>
                        <button class="btn btn-success" onclick="event.stopPropagation(); buyApp(${app.id})">
                            <i class="fas fa-shopping-cart"></i> شراء
                        </button>
                    </div>
                </div>
            `;
            
            return card;
        }
        
        // Show app details
        async function showAppDetails(appId) {
            try {
                const response = await fetch(`/api/apps/${appId}`);
                const data = await response.json();
                
                if (data.success) {
                    const app = data.app;
                    
                    document.getElementById('app-modal-title').textContent = app.name;
                    
                    document.getElementById('app-modal-content').innerHTML = `
                        <div style="margin-bottom: 20px;">
                            <div class="d-flex align-center justify-between">
                                <div>
                                    <h4 style="color: var(--light-accent);">${app.price_btc} BTC</h4>
                                </div>
                                <div>
                                    <span class="badge">${app.category}</span>
                                </div>
                            </div>
                            
                            <p style="margin: 15px 0; color: var(--light);">${app.description}</p>
                            
                            <div style="background: var(--primary); padding: 15px; border-radius: 8px; margin: 15px 0;">
                                <div><strong>المطور:</strong> ${app.developer_name}</div>
                                <div><strong>التنزيلات:</strong> ${app.downloads}</div>
                                <div><strong>المبيعات:</strong> ${app.sales}</div>
                            </div>
                            
                            ${currentUser ? `
                                <button class="btn btn-success w-100" onclick="buyApp(${app.id})">
                                    <i class="fas fa-shopping-cart"></i> شراء التطبيق
                                </button>
                            ` : `
                                <div class="alert alert-warning">
                                    <i class="fas fa-exclamation-triangle"></i>
                                    يجب تسجيل الدخول لشراء التطبيق
                                </div>
                            `}
                        </div>
                    `;
                    
                    document.getElementById('app-modal').classList.add('active');
                }
            } catch (error) {
                console.error('Error loading app details:', error);
            }
        }
        
        // Close app modal
        function closeAppModal() {
            document.getElementById('app-modal').classList.remove('active');
        }
        
        // Buy app
        async function buyApp(appId) {
            if (!currentUser) {
                showAlert('يجب تسجيل الدخول أولاً', 'error');
                showSection('login');
                return;
            }
            
            try {
                const response = await fetch(`/api/payment/create/${appId}`, {
                    method: 'POST'
                });
                
                const data = await response.json();
                
                if (data.success) {
                    showPaymentModal(data.payment);
                } else {
                    showAlert(data.error || 'فشل إنشاء طلب الدفع', 'error');
                }
            } catch (error) {
                console.error('Error creating payment:', error);
                showAlert('حدث خطأ في الاتصال', 'error');
            }
        }
        
        // Show payment modal
        function showPaymentModal(paymentData) {
            document.getElementById('payment-content').innerHTML = `
                <div class="payment-qr">
                    <img src="data:image/png;base64,${paymentData.qr_code}" alt="Bitcoin QR Code">
                </div>
                
                <div class="wallet-address">
                    ${paymentData.bitcoin_address}
                </div>
                
                <div style="text-align: center; margin: 20px 0;">
                    <div style="font-size: 1.5rem; font-weight: bold; color: var(--warning);">
                        ${paymentData.amount_btc} BTC
                    </div>
                    <div style="color: var(--light-accent);">
                        ≈ $${paymentData.amount_usd.toFixed(2)}
                    </div>
                </div>
                
                <div class="payment-status status-waiting" id="payment-status">
                    <i class="fas fa-clock"></i>
                    <span>بانتظار الدفع...</span>
                </div>
                
                <div style="text-align: center; margin-top: 20px;">
                    <button class="btn btn-info" onclick="checkPaymentStatus('${paymentData.payment_id}')">
                        <i class="fas fa-sync"></i> التحقق من حالة الدفع
                    </button>
                </div>
                
                <div style="margin-top: 20px; font-size: 0.9rem; color: var(--light-accent); text-align: center;">
                    <i class="fas fa-info-circle"></i>
                    <span>يمكن أن تستغرق المعاملة حتى 30 دقيقة لتظهر</span>
                </div>
            `;
            
            document.getElementById('payment-modal').classList.add('active');
            
            // Start checking payment status
            startPaymentStatusCheck(paymentData.payment_id);
        }
        
        // Close modal
        function closeModal() {
            document.getElementById('payment-modal').classList.remove('active');
        }
        
        // Check payment status
        async function checkPaymentStatus(paymentId) {
            try {
                const response = await fetch(`/api/payment/status/${paymentId}`);
                const data = await response.json();
                
                if (data.success) {
                    const statusDiv = document.getElementById('payment-status');
                    
                    if (data.payment.paid) {
                        if (data.payment.confirmed) {
                            statusDiv.className = 'payment-status status-confirmed';
                            statusDiv.innerHTML = `<i class="fas fa-check-circle"></i> <span>تم تأكيد الدفع بنجاح!</span>`;
                            
                            // Close modal after 3 seconds
                            setTimeout(() => {
                                closeModal();
                                showAlert('تم تأكيد الدفع بنجاح', 'success');
                            }, 3000);
                        } else {
                            statusDiv.className = 'payment-status status-waiting';
                            statusDiv.innerHTML = `<i class="fas fa-clock"></i> <span>${data.payment.message}</span>`;
                        }
                    } else {
                        statusDiv.className = 'payment-status status-pending';
                        statusDiv.innerHTML = `<i class="fas fa-clock"></i> <span>${data.payment.message}</span>`;
                    }
                }
            } catch (error) {
                console.error('Error checking payment status:', error);
            }
        }
        
        // Start payment status check
        function startPaymentStatusCheck(paymentId) {
            // Check every 30 seconds
            const interval = setInterval(() => {
                if (!document.getElementById('payment-modal').classList.contains('active')) {
                    clearInterval(interval);
                    return;
                }
                checkPaymentStatus(paymentId);
            }, 30000);
        }
        
        // Load profile
        async function loadProfile() {
            try {
                const response = await fetch('/api/user/me');
                const data = await response.json();
                
                if (data.success) {
                    const user = data.user;
                    
                    document.getElementById('profile-content').innerHTML = `
                        <div class="profile-header">
                            <div class="profile-avatar">
                                ${user.username.charAt(0).toUpperCase()}
                            </div>
                            <div class="profile-info">
                                <h2>${user.username}</h2>
                                <div class="badge ${user.role === 'admin' ? 'badge-admin' : user.role === 'developer' ? 'badge-developer' : 'badge-user'}">
                                    ${user.role === 'admin' ? 'مدير' : user.role === 'developer' ? 'مطور' : 'مستخدم'}
                                </div>
                            </div>
                        </div>
                        
                        <div class="tabs">
                            <button class="tab-btn active" onclick="showProfileTab('info')">المعلومات</button>
                            <button class="tab-btn" onclick="showProfileTab('orders')">الطلبات</button>
                            <button class="tab-btn" onclick="showProfileTab('notifications')">الإشعارات</button>
                            <button class="tab-btn" onclick="showProfileTab('settings')">الإعدادات</button>
                        </div>
                        
                        <div id="profile-tab-content">
                            <!-- Tab content will be loaded here -->
                        </div>
                    `;
                    
                    // Load default tab
                    showProfileTab('info');
                }
            } catch (error) {
                console.error('Error loading profile:', error);
            }
        }
        
        // Show profile tab
        async function showProfileTab(tabName) {
            // Update active tab
            document.querySelectorAll('#profile-section .tab-btn').forEach(btn => {
                btn.classList.remove('active');
            });
            event.target.classList.add('active');
            
            const tabContent = document.getElementById('profile-tab-content');
            
            switch (tabName) {
                case 'info':
                    await loadProfileInfo();
                    break;
                case 'orders':
                    await loadUserOrders();
                    break;
                case 'notifications':
                    await loadUserNotifications();
                    break;
                case 'settings':
                    loadProfileSettings();
                    break;
            }
        }
        
        // Load profile info
        async function loadProfileInfo() {
            try {
                const response = await fetch('/api/user/me');
                const data = await response.json();
                
                if (data.success) {
                    const user = data.user;
                    
                    document.getElementById('profile-tab-content').innerHTML = `
                        <div class="card">
                            <h3><i class="fas fa-info-circle"></i> المعلومات الشخصية</h3>
                            <div style="margin-top: 15px;">
                                <div style="margin-bottom: 10px;"><strong>الاسم الكامل:</strong> ${user.full_name || 'غير محدد'}</div>
                                <div style="margin-bottom: 10px;"><strong>البريد الإلكتروني:</strong> ${user.email}</div>
                                <div style="margin-bottom: 10px;"><strong>عنوان Bitcoin:</strong> ${user.bitcoin_address || 'غير محدد'}</div>
                                <div style="margin-bottom: 10px;"><strong>تاريخ التسجيل:</strong> ${new Date(user.created_at).toLocaleDateString('ar-SA')}</div>
                                <div style="margin-bottom: 10px;"><strong>آخر تسجيل دخول:</strong> ${user.last_login ? new Date(user.last_login).toLocaleString('ar-SA') : 'غير متاح'}</div>
                            </div>
                        </div>
                        
                        ${user.role === 'developer' ? `
                            <div class="card">
                                <h3><i class="fas fa-chart-bar"></i> الإحصائيات المالية</h3>
                                <div style="margin-top: 15px;">
                                    <div style="margin-bottom: 10px;"><strong>الرصيد الحالي:</strong> ${user.balance_btc} BTC</div>
                                    <div style="margin-bottom: 10px;"><strong>إجمالي الأرباح:</strong> ${user.total_earned_btc} BTC</div>
                                    <div style="margin-bottom: 10px;"><strong>رصيد الإعلانات:</strong> $${user.ads_balance_usd}</div>
                                    <div style="margin-bottom: 10px;"><strong>إجمالي إنفاق الإعلانات:</strong> $${user.total_spent_ads_usd}</div>
                                </div>
                            </div>
                        ` : ''}
                    `;
                }
            } catch (error) {
                console.error('Error loading profile info:', error);
            }
        }
        
        // Load user orders
        async function loadUserOrders() {
            try {
                const response = await fetch('/api/user/orders');
                const data = await response.json();
                
                if (data.success) {
                    if (data.orders.length > 0) {
                        let html = `
                            <div class="table-container">
                                <table>
                                    <thead>
                                        <tr>
                                            <th>رقم الطلب</th>
                                            <th>التطبيق</th>
                                            <th>المبلغ</th>
                                            <th>الحالة</th>
                                            <th>التاريخ</th>
                                            <th>خيارات</th>
                                        </tr>
                                    </thead>
                                    <tbody>
                        `;
                        
                        data.orders.forEach(order => {
                            const statusColor = order.status === 'confirmed' ? 'badge-success' : 
                                              order.status === 'paid' ? 'badge-warning' : 'badge-danger';
                            const statusText = order.status === 'confirmed' ? 'مؤكد' :
                                              order.status === 'paid' ? 'مدفوع' :
                                              order.status === 'pending' ? 'قيد الانتظار' : 'منتهي';
                            
                            html += `
                                <tr>
                                    <td>#${order.id}</td>
                                    <td>${order.app_name}</td>
                                    <td>${order.amount_btc} BTC</td>
                                    <td><span class="badge ${statusColor}">${statusText}</span></td>
                                    <td>${new Date(order.created_at).toLocaleDateString('ar-SA')}</td>
                                    <td>
                                        ${order.status === 'confirmed' ? `
                                            <button class="btn btn-info btn-sm" onclick="downloadApp(${order.app_id}, '${order.download_code}')">
                                                <i class="fas fa-download"></i>
                                            </button>
                                        ` : ''}
                                    </td>
                                </tr>
                            `;
                        });
                        
                        html += `</tbody></table></div>`;
                        document.getElementById('profile-tab-content').innerHTML = html;
                    } else {
                        document.getElementById('profile-tab-content').innerHTML = `
                            <div class="empty-state">
                                <i class="fas fa-receipt"></i>
                                <h3>لا توجد طلبات</h3>
                                <p>لم تقم بشراء أي تطبيقات بعد.</p>
                            </div>
                        `;
                    }
                }
            } catch (error) {
                console.error('Error loading user orders:', error);
            }
        }
        
        // Load user notifications
        async function loadUserNotifications() {
            try {
                const response = await fetch('/api/user/notifications');
                const data = await response.json();
                
                if (data.success) {
                    if (data.notifications.length > 0) {
                        let html = '';
                        
                        data.notifications.forEach(notification => {
                            const typeClass = notification.type === 'success' ? 'alert-success' :
                                            notification.type === 'warning' ? 'alert-warning' :
                                            notification.type === 'error' ? 'alert-error' : 'alert-info';
                            
                            html += `
                                <div class="alert ${typeClass} ${notification.is_read ? '' : 'unread'}" style="cursor: pointer;" onclick="markNotificationRead(${notification.id})">
                                    <i class="fas fa-bell"></i>
                                    <div style="flex: 1;">
                                        <div><strong>${notification.title}</strong></div>
                                        <div style="font-size: 0.9rem;">${notification.message}</div>
                                        <div style="font-size: 0.8rem; margin-top: 5px; color: inherit; opacity: 0.8;">
                                            ${new Date(notification.created_at).toLocaleString('ar-SA')}
                                        </div>
                                    </div>
                                    ${notification.is_read ? '' : '<div class="badge badge-warning">جديد</div>'}
                                </div>
                            `;
                        });
                        
                        document.getElementById('profile-tab-content').innerHTML = html;
                    } else {
                        document.getElementById('profile-tab-content').innerHTML = `
                            <div class="empty-state">
                                <i class="fas fa-bell-slash"></i>
                                <h3>لا توجد إشعارات</h3>
                                <p>لا توجد إشعارات جديدة.</p>
                            </div>
                        `;
                    }
                }
            } catch (error) {
                console.error('Error loading notifications:', error);
            }
        }
        
        // Load profile settings
        function loadProfileSettings() {
            document.getElementById('profile-tab-content').innerHTML = `
                <div class="card">
                    <h3><i class="fas fa-cog"></i> إعدادات الحساب</h3>
                    
                    <form id="profile-settings-form" style="margin-top: 20px;">
                        <div class="form-group">
                            <label class="form-label">الاسم الكامل</label>
                            <input type="text" class="form-input" id="profile-fullname" value="${currentUser.full_name || ''}">
                        </div>
                        
                        <div class="form-group">
                            <label class="form-label">البريد الإلكتروني</label>
                            <input type="email" class="form-input" id="profile-email" value="${currentUser.email}">
                        </div>
                        
                        <div class="form-group">
                            <label class="form-label">عنوان Bitcoin</label>
                            <input type="text" class="form-input" id="profile-bitcoin" value="${currentUser.bitcoin_address || ''}" placeholder="لتلقي المدفوعات">
                        </div>
                        
                        <div class="alert alert-info">
                            <i class="fas fa-info-circle"></i>
                            <span>لترقية حسابك إلى مطور، يجب إضافة عنوان Bitcoin أولاً</span>
                        </div>
                        
                        <div class="d-flex gap-10">
                            <button type="submit" class="btn btn-success">
                                <i class="fas fa-save"></i> حفظ التغييرات
                            </button>
                            
                            ${currentUser.role === 'user' ? `
                                <button type="button" class="btn btn-warning" onclick="upgradeToDeveloper()">
                                    <i class="fas fa-code"></i> ترقية إلى مطور
                                </button>
                            ` : ''}
                        </div>
                    </form>
                </div>
            `;
            
            // Add form submit event
            document.getElementById('profile-settings-form').addEventListener('submit', async function(e) {
                e.preventDefault();
                await updateProfile();
            });
        }
        
        // Update profile
        async function updateProfile() {
            const fullname = document.getElementById('profile-fullname').value;
            const email = document.getElementById('profile-email').value;
            const bitcoin = document.getElementById('profile-bitcoin').value;
            
            try {
                const response = await fetch('/api/user/profile', {
                    method: 'PUT',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({
                        full_name: fullname,
                        email: email,
                        bitcoin_address: bitcoin
                    })
                });
                
                const data = await response.json();
                
                if (data.success) {
                    showAlert('تم تحديث الملف الشخصي بنجاح', 'success');
                    currentUser = data.user;
                } else {
                    showAlert(data.error || 'فشل تحديث الملف الشخصي', 'error');
                }
            } catch (error) {
                showAlert('حدث خطأ في الاتصال', 'error');
                console.error('Error updating profile:', error);
            }
        }
        
        // Upgrade to developer
        async function upgradeToDeveloper() {
            if (!confirm('هل تريد ترقية حسابك إلى مطور؟ يمكنك بعدها رفع التطبيقات وبيعها.')) {
                return;
            }
            
            try {
                const response = await fetch('/api/user/upgrade', {
                    method: 'POST'
                });
                
                const data = await response.json();
                
                if (data.success) {
                    showAlert('تم ترقية حسابك إلى مطور بنجاح', 'success');
                    currentUser.role = 'developer';
                    updateUIForLoggedInUser();
                    loadProfile();
                } else {
                    showAlert(data.error || 'فشل ترقية الحساب', 'error');
                }
            } catch (error) {
                showAlert('حدث خطأ في الاتصال', 'error');
                console.error('Error upgrading account:', error);
            }
        }
        
        // Mark notification as read
        async function markNotificationRead(notificationId) {
            try {
                await fetch(`/api/user/notifications/${notificationId}/read`, {
                    method: 'POST'
                });
                
                // Reload notifications
                showProfileTab('notifications');
            } catch (error) {
                console.error('Error marking notification as read:', error);
            }
        }
        
        // Download app
        async function downloadApp(appId, downloadCode) {
            try {
                const response = await fetch(`/api/apps/${appId}/download/${downloadCode}`);
                
                if (response.ok) {
                    const blob = await response.blob();
                    const url = window.URL.createObjectURL(blob);
                    const a = document.createElement('a');
                    a.href = url;
                    a.download = `app-${appId}.zip`;
                    document.body.appendChild(a);
                    a.click();
                    window.URL.revokeObjectURL(url);
                    document.body.removeChild(a);
                } else {
                    showAlert('فشل تحميل التطبيق', 'error');
                }
            } catch (error) {
                console.error('Error downloading app:', error);
                showAlert('حدث خطأ في التحميل', 'error');
            }
        }
        
        // Load developer panel
        async function loadDeveloperPanel() {
            try {
                const response = await fetch('/api/developer/dashboard');
                const data = await response.json();
                
                if (data.success) {
                    document.getElementById('developer-content').innerHTML = `
                        <h1><i class="fas fa-code"></i> لوحة المطور</h1>
                        
                        <div class="stats-grid">
                            <div class="stat-card">
                                <div class="stat-icon"><i class="fas fa-box"></i></div>
                                <div class="stat-value">${data.stats.apps_count}</div>
                                <div class="stat-label">تطبيق</div>
                            </div>
                            <div class="stat-card">
                                <div class="stat-icon"><i class="fas fa-shopping-cart"></i></div>
                                <div class="stat-value">${data.stats.total_sales}</div>
                                <div class="stat-label">بيع</div>
                            </div>
                            <div class="stat-card">
                                <div class="stat-icon"><i class="fas fa-bitcoin"></i></div>
                                <div class="stat-value">${data.stats.balance_btc}</div>
                                <div class="stat-label">BTC رصيد</div>
                            </div>
                            <div class="stat-card">
                                <div class="stat-icon"><i class="fas fa-dollar-sign"></i></div>
                                <div class="stat-value">$${data.stats.ads_balance_usd}</div>
                                <div class="stat-label">رصيد إعلانات</div>
                            </div>
                        </div>
                        
                        <div class="tabs mt-20">
                            <button class="tab-btn active" onclick="showDeveloperTab('apps')">تطبيقاتي</button>
                            <button class="tab-btn" onclick="showDeveloperTab('add-app')">إضافة تطبيق</button>
                            <button class="tab-btn" onclick="showDeveloperTab('ads')">الإعلانات</button>
                            <button class="tab-btn" onclick="showDeveloperTab('earnings')">الأرباح</button>
                        </div>
                        
                        <div id="developer-tab-content">
                            <!-- Tab content will be loaded here -->
                        </div>
                    `;
                    
                    // Load default tab
                    showDeveloperTab('apps');
                }
            } catch (error) {
                console.error('Error loading developer panel:', error);
            }
        }
        
        // Show developer tab
        async function showDeveloperTab(tabName) {
            // Update active tab
            document.querySelectorAll('#developer-section .tab-btn').forEach(btn => {
                btn.classList.remove('active');
            });
            event.target.classList.add('active');
            
            const tabContent = document.getElementById('developer-tab-content');
            
            switch (tabName) {
                case 'apps':
                    await loadDeveloperApps();
                    break;
                case 'add-app':
                    showAddAppForm();
                    break;
                case 'ads':
                    await loadDeveloperAds();
                    break;
                case 'earnings':
                    await loadDeveloperEarnings();
                    break;
            }
        }
        
        // Load developer apps
        async function loadDeveloperApps() {
            try {
                const response = await fetch('/api/developer/apps');
                const data = await response.json();
                
                if (data.success) {
                    if (data.apps.length > 0) {
                        let html = `
                            <div class="d-flex justify-between align-center mb-20">
                                <h3>تطبيقاتي</h3>
                                <button class="btn btn-success" onclick="showDeveloperTab('add-app')">
                                    <i class="fas fa-plus"></i> إضافة تطبيق
                                </button>
                            </div>
                            
                            <div class="table-container">
                                <table>
                                    <thead>
                                        <tr>
                                            <th>اسم التطبيق</th>
                                            <th>السعر</th>
                                            <th>التنزيلات</th>
                                            <th>المبيعات</th>
                                            <th>الإيرادات</th>
                                            <th>الحالة</th>
                                            <th>خيارات</th>
                                        </tr>
                                    </thead>
                                    <tbody>
                        `;
                        
                        data.apps.forEach(app => {
                            html += `
                                <tr>
                                    <td><strong>${app.name}</strong><br><small>${app.category}</small></td>
                                    <td>${app.price_btc} BTC</td>
                                    <td>${app.downloads}</td>
                                    <td>${app.sales}</td>
                                    <td>${app.revenue_btc} BTC</td>
                                    <td>
                                        <span class="badge ${app.is_active ? 'badge-success' : 'badge-danger'}">
                                            ${app.is_active ? 'نشط' : 'غير نشط'}
                                        </span>
                                        ${app.featured ? '<span class="badge badge-warning">مميز</span>' : ''}
                                    </td>
                                    <td>
                                        <button class="btn btn-info btn-sm" onclick="editApp(${app.id})">
                                            <i class="fas fa-edit"></i>
                                        </button>
                                        <button class="btn btn-danger btn-sm" onclick="deleteApp(${app.id})">
                                            <i class="fas fa-trash"></i>
                                        </button>
                                    </td>
                                </tr>
                            `;
                        });
                        
                        html += `</tbody></table></div>`;
                        document.getElementById('developer-tab-content').innerHTML = html;
                    } else {
                        document.getElementById('developer-tab-content').innerHTML = `
                            <div class="empty-state">
                                <i class="fas fa-box-open"></i>
                                <h3>لا توجد تطبيقات</h3>
                                <p>لم تقم بإضافة أي تطبيقات بعد.</p>
                                <button class="btn btn-success mt-20" onclick="showDeveloperTab('add-app')">
                                    <i class="fas fa-plus"></i> إضافة أول تطبيق
                                </button>
                            </div>
                        `;
                    }
                }
            } catch (error) {
                console.error('Error loading developer apps:', error);
            }
        }
        
        // Show add app form
        function showAddAppForm() {
            document.getElementById('developer-tab-content').innerHTML = `
                <div class="card">
                    <h3><i class="fas fa-plus"></i> إضافة تطبيق جديد</h3>
                    
                    <form id="add-app-form" style="margin-top: 20px;">
                        <div class="form-group">
                            <label class="form-label">اسم التطبيق</label>
                            <input type="text" class="form-input" id="app-name" required>
                        </div>
                        
                        <div class="form-group">
                            <label class="form-label">وصف التطبيق</label>
                            <textarea class="form-input" id="app-description" rows="4" required></textarea>
                        </div>
                        
                        <div class="form-group">
                            <label class="form-label">السعر (BTC)</label>
                            <input type="number" class="form-input" id="app-price" step="0.00000001" min="0.00000001" required>
                            <small style="color: var(--light-accent);">السعر بالبتكوين (مثال: 0.001 = حوالي $65)</small>
                        </div>
                        
                        <div class="form-group">
                            <label class="form-label">الفئة</label>
                            <select class="form-input" id="app-category" required>
                                <option value="أدوات">أدوات</option>
                                <option value="ألعاب">ألعاب</option>
                                <option value="تعليمي">تعليمي</option>
                                <option value="تطوير">تطوير</option>
                                <option value="أمني">أمني</option>
                                <option value="عام">عام</option>
                            </select>
                        </div>
                        
                        <div class="form-group">
                            <label class="form-label">ملف التطبيق (ZIP)</label>
                            <input type="file" class="form-input" id="app-file" accept=".zip" required>
                            <small style="color: var(--light-accent);">يجب أن يكون الملف بصيغة ZIP ولا يتعدى 100 ميجابايت</small>
                        </div>
                        
                        <div class="alert alert-info">
                            <i class="fas fa-info-circle"></i>
                            <span>عمولة المنصة: 10% من كل عملية بيع</span>
                        </div>
                        
                        <div class="d-flex gap-10">
                            <button type="submit" class="btn btn-success">
                                <i class="fas fa-save"></i> إضافة التطبيق
                            </button>
                            <button type="button" class="btn" onclick="showDeveloperTab('apps')">
                                <i class="fas fa-times"></i> إلغاء
                            </button>
                        </div>
                    </form>
                </div>
            `;
            
            // Add form submit event
            document.getElementById('add-app-form').addEventListener('submit', async function(e) {
                e.preventDefault();
                await addApp();
            });
        }
        
        // Add app
        async function addApp() {
            const name = document.getElementById('app-name').value;
            const description = document.getElementById('app-description').value;
            const price = parseFloat(document.getElementById('app-price').value);
            const category = document.getElementById('app-category').value;
            const fileInput = document.getElementById('app-file');
            
            if (!fileInput.files[0]) {
                showAlert('يرجى اختيار ملف التطبيق', 'error');
                return;
            }
            
            // Validate price
            if (price <= 0) {
                showAlert('يرجى إدخال سعر صحيح', 'error');
                return;
            }
            
            // Create form data
            const formData = new FormData();
            formData.append('name', name);
            formData.append('description', description);
            formData.append('price_btc', price);
            formData.append('category', category);
            formData.append('file', fileInput.files[0]);
            
            try {
                const response = await fetch('/api/developer/apps', {
                    method: 'POST',
                    body: formData
                });
                
                const data = await response.json();
                
                if (data.success) {
                    showAlert('تم إضافة التطبيق بنجاح', 'success');
                    showDeveloperTab('apps');
                } else {
                    showAlert(data.error || 'فشل إضافة التطبيق', 'error');
                }
            } catch (error) {
                showAlert('حدث خطأ في الاتصال', 'error');
                console.error('Error adding app:', error);
            }
        }
        
        // Edit app
        async function editApp(appId) {
            try {
                const response = await fetch(`/api/apps/${appId}`);
                const data = await response.json();
                
                if (data.success) {
                    const app = data.app;
                    
                    document.getElementById('developer-tab-content').innerHTML = `
                        <div class="card">
                            <h3><i class="fas fa-edit"></i> تعديل التطبيق</h3>
                            
                            <form id="edit-app-form" style="margin-top: 20px;">
                                <div class="form-group">
                                    <label class="form-label">اسم التطبيق</label>
                                    <input type="text" class="form-input" id="edit-app-name" value="${app.name}" required>
                                </div>
                                
                                <div class="form-group">
                                    <label class="form-label">وصف التطبيق</label>
                                    <textarea class="form-input" id="edit-app-description" rows="4" required>${app.description}</textarea>
                                </div>
                                
                                <div class="form-group">
                                    <label class="form-label">السعر (BTC)</label>
                                    <input type="number" class="form-input" id="edit-app-price" step="0.00000001" min="0.00000001" value="${app.price_btc}" required>
                                </div>
                                
                                <div class="form-group">
                                    <label class="form-label">الفئة</label>
                                    <select class="form-input" id="edit-app-category" required>
                                        <option value="أدوات" ${app.category === 'أدوات' ? 'selected' : ''}>أدوات</option>
                                        <option value="ألعاب" ${app.category === 'ألعاب' ? 'selected' : ''}>ألعاب</option>
                                        <option value="تعليمي" ${app.category === 'تعليمي' ? 'selected' : ''}>تعليمي</option>
                                        <option value="تطوير" ${app.category === 'تطوير' ? 'selected' : ''}>تطوير</option>
                                        <option value="أمني" ${app.category === 'أمني' ? 'selected' : ''}>أمني</option>
                                        <option value="عام" ${app.category === 'عام' ? 'selected' : ''}>عام</option>
                                    </select>
                                </div>
                                
                                <div class="d-flex gap-10">
                                    <button type="submit" class="btn btn-success">
                                        <i class="fas fa-save"></i> حفظ التغييرات
                                    </button>
                                    <button type="button" class="btn" onclick="showDeveloperTab('apps')">
                                        <i class="fas fa-times"></i> إلغاء
                                    </button>
                                </div>
                            </form>
                        </div>
                    `;
                    
                    // Add form submit event
                    document.getElementById('edit-app-form').addEventListener('submit', async function(e) {
                        e.preventDefault();
                        await updateApp(appId);
                    });
                }
            } catch (error) {
                console.error('Error loading app for edit:', error);
            }
        }
        
        // Update app
        async function updateApp(appId) {
            const name = document.getElementById('edit-app-name').value;
            const description = document.getElementById('edit-app-description').value;
            const price = parseFloat(document.getElementById('edit-app-price').value);
            const category = document.getElementById('edit-app-category').value;
            
            try {
                const response = await fetch(`/api/developer/apps/${appId}`, {
                    method: 'PUT',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({
                        name,
                        description,
                        price_btc: price,
                        category
                    })
                });
                
                const data = await response.json();
                
                if (data.success) {
                    showAlert('تم تحديث التطبيق بنجاح', 'success');
                    showDeveloperTab('apps');
                } else {
                    showAlert(data.error || 'فشل تحديث التطبيق', 'error');
                }
            } catch (error) {
                showAlert('حدث خطأ في الاتصال', 'error');
                console.error('Error updating app:', error);
            }
        }
        
        // Delete app
        async function deleteApp(appId) {
            if (!confirm('هل أنت متأكد من حذف هذا التطبيق؟ لا يمكن التراجع عن هذا الإجراء.')) {
                return;
            }
            
            try {
                const response = await fetch(`/api/developer/apps/${appId}`, {
                    method: 'DELETE'
                });
                
                const data = await response.json();
                
                if (data.success) {
                    showAlert('تم حذف التطبيق بنجاح', 'success');
                    loadDeveloperApps();
                } else {
                    showAlert(data.error || 'فشل حذف التطبيق', 'error');
                }
            } catch (error) {
                showAlert('حدث خطأ في الاتصال', 'error');
                console.error('Error deleting app:', error);
            }
        }
        
        // Load developer ads
        async function loadDeveloperAds() {
            try {
                const response = await fetch('/api/developer/ads');
                const data = await response.json();
                
                if (data.success) {
                    document.getElementById('developer-tab-content').innerHTML = `
                        <div class="d-flex justify-between align-center mb-20">
                            <h3>إعلاناتي</h3>
                            <button class="btn btn-success" onclick="showCreateAdForm()">
                                <i class="fas fa-plus"></i> إنشاء إعلان
                            </button>
                        </div>
                        
                        ${data.ads.length > 0 ? `
                            <div class="table-container">
                                <table>
                                    <thead>
                                        <tr>
                                            <th>التطبيق</th>
                                            <th>الميزانية</th>
                                            <th>المصروف</th>
                                            <th>النقرات</th>
                                            <th>المشاهدات</th>
                                            <th>الحالة</th>
                                            <th>تاريخ الإنشاء</th>
                                        </tr>
                                    </thead>
                                    <tbody>
                                        ${data.ads.map(ad => `
                                            <tr>
                                                <td>${ad.app_name}</td>
                                                <td>$${ad.budget_usd}</td>
                                                <td>$${ad.spent_usd}</td>
                                                <td>${ad.clicks}</td>
                                                <td>${ad.impressions}</td>
                                                <td>
                                                    <span class="badge ${ad.status === 'active' ? 'badge-success' : 'badge-danger'}">
                                                        ${ad.status === 'active' ? 'نشط' : 'منتهي'}
                                                    </span>
                                                </td>
                                                <td>${new Date(ad.created_at).toLocaleDateString('ar-SA')}</td>
                                            </tr>
                                        `).join('')}
                                    </tbody>
                                </table>
                            </div>
                        ` : `
                            <div class="empty-state">
                                <i class="fas fa-bullhorn"></i>
                                <h3>لا توجد إعلانات</h3>
                                <p>لم تقم بإنشاء أي إعلانات بعد.</p>
                                <button class="btn btn-success mt-20" onclick="showCreateAdForm()">
                                    <i class="fas fa-plus"></i> إنشاء أول إعلان
                                </button>
                            </div>
                        `}
                        
                        <div class="card mt-20">
                            <h4><i class="fas fa-info-circle"></i> معلومات عن الإعلانات</h4>
                            <ul style="margin-top: 10px; color: var(--light-accent);">
                                <li>سعر النقرة: $${config.ADS_COST_PER_CLICK}</li>
                                <li>الحد الأدنى للميزانية: $${config.ADS_MIN_BUDGET}</li>
                                <li>يمكنك إضافة رصيد إعلانات من صفحة الإعدادات</li>
                            </ul>
                        </div>
                    `;
                }
            } catch (error) {
                console.error('Error loading developer ads:', error);
            }
        }
        
        // Show create ad form
        function showCreateAdForm() {
            document.getElementById('developer-tab-content').innerHTML = `
                <div class="card">
                    <h3><i class="fas fa-bullhorn"></i> إنشاء إعلان جديد</h3>
                    
                    <form id="create-ad-form" style="margin-top: 20px;">
                        <div class="form-group">
                            <label class="form-label">التطبيق</label>
                            <select class="form-input" id="ad-app-id" required>
                                <option value="">اختر تطبيقاً</option>
                                <!-- Apps will be loaded here -->
                            </select>
                        </div>
                        
                        <div class="form-group">
                            <label class="form-label">الميزانية ($)</label>
                            <input type="number" class="form-input" id="ad-budget" step="0.01" min="${config.ADS_MIN_BUDGET}" required>
                            <small style="color: var(--light-accent);">الحد الأدنى: $${config.ADS_MIN_BUDGET}</small>
                        </div>
                        
                        <div class="form-group">
                            <label class="form-label">مدة العرض المميز (أيام)</label>
                            <input type="number" class="form-input" id="ad-days" min="0" value="0">
                            <small style="color: var(--light-accent);">صفر يعني إعلان بالنقرة فقط، $${config.ADS_COST_PER_DAY} لكل يوم</small>
                        </div>
                        
                        <div class="alert alert-info">
                            <i class="fas fa-info-circle"></i>
                            <span>التكلفة الإجمالية = الميزانية + (مدة العرض × ${config.ADS_COST_PER_DAY})</span>
                        </div>
                        
                        <div class="d-flex gap-10">
                            <button type="submit" class="btn btn-success">
                                <i class="fas fa-save"></i> إنشاء الإعلان
                            </button>
                            <button type="button" class="btn" onclick="showDeveloperTab('ads')">
                                <i class="fas fa-times"></i> إلغاء
                            </button>
                        </div>
                    </form>
                </div>
            `;
            
            // Load developer apps for dropdown
            loadDeveloperAppsForAds();
            
            // Add form submit event
            document.getElementById('create-ad-form').addEventListener('submit', async function(e) {
                e.preventDefault();
                await createAd();
            });
        }
        
        // Load developer apps for ads dropdown
        async function loadDeveloperAppsForAds() {
            try {
                const response = await fetch('/api/developer/apps');
                const data = await response.json();
                
                if (data.success && data.apps.length > 0) {
                    const select = document.getElementById('ad-app-id');
                    data.apps.forEach(app => {
                        const option = document.createElement('option');
                        option.value = app.id;
                        option.textContent = `${app.name} (${app.price_btc} BTC)`;
                        select.appendChild(option);
                    });
                }
            } catch (error) {
                console.error('Error loading apps for ads:', error);
            }
        }
        
        // Create ad
        async function createAd() {
            const appId = parseInt(document.getElementById('ad-app-id').value);
            const budget = parseFloat(document.getElementById('ad-budget').value);
            const days = parseInt(document.getElementById('ad-days').value) || 0;
            
            // Validate budget
            if (budget < config.ADS_MIN_BUDGET) {
                showAlert(`الميزانية يجب أن تكون على الأقل $${config.ADS_MIN_BUDGET}`, 'error');
                return;
            }
            
            // Calculate total cost
            const totalCost = budget + (days * config.ADS_COST_PER_DAY);
            
            try {
                const response = await fetch('/api/developer/ads', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({
                        app_id: appId,
                        budget_usd: totalCost,
                        days: days || null
                    })
                });
                
                const data = await response.json();
                
                if (data.success) {
                    showAlert('تم إنشاء الإعلان بنجاح', 'success');
                    showDeveloperTab('ads');
                } else {
                    showAlert(data.error || 'فشل إنشاء الإعلان', 'error');
                }
            } catch (error) {
                showAlert('حدث خطأ في الاتصال', 'error');
                console.error('Error creating ad:', error);
            }
        }
        
        // Load developer earnings
        async function loadDeveloperEarnings() {
            try {
                const response = await fetch('/api/developer/earnings');
                const data = await response.json();
                
                if (data.success) {
                    let html = `
                        <h3><i class="fas fa-money-bill-wave"></i> الأرباح</h3>
                        
                        <div class="card mt-20">
                            <div class="d-flex justify-between align-center">
                                <div>
                                    <h4>الرصيد الحالي</h4>
                                    <div style="font-size: 2rem; color: var(--warning); font-weight: bold;">${data.balance} BTC</div>
                                </div>
                                <div>
                                    <button class="btn btn-success" onclick="withdrawEarnings()" ${data.balance <= 0 ? 'disabled' : ''}>
                                        <i class="fas fa-wallet"></i> سحب الأرباح
                                    </button>
                                </div>
                            </div>
                        </div>
                    `;
                    
                    if (data.transactions.length > 0) {
                        html += `
                            <div class="card mt-20">
                                <h4>سجل المعاملات</h4>
                                <div class="table-container mt-20">
                                    <table>
                                        <thead>
                                            <tr>
                                                <th>المبلغ</th>
                                                <th>الوصف</th>
                                                <th>التاريخ</th>
                                            </tr>
                                        </thead>
                                        <tbody>
                                            ${data.transactions.map(tx => `
                                                <tr>
                                                    <td style="color: ${tx.amount_btc > 0 ? 'var(--success)' : 'var(--danger)'}">
                                                        ${tx.amount_btc > 0 ? '+' : ''}${tx.amount_btc} BTC
                                                    </td>
                                                    <td>${tx.description || '-'}</td>
                                                    <td>${new Date(tx.created_at).toLocaleString('ar-SA')}</td>
                                                </tr>
                                            `).join('')}
                                        </tbody>
                                    </table>
                                </div>
                            </div>
                        `;
                    }
                    
                    document.getElementById('developer-tab-content').innerHTML = html;
                }
            } catch (error) {
                console.error('Error loading developer earnings:', error);
            }
        }
        
        // Withdraw earnings
        async function withdrawEarnings() {
            if (!currentUser.bitcoin_address) {
                showAlert('يجب إضافة عنوان Bitcoin أولاً لسحب الأرباح', 'error');
                showProfileTab('settings');
                return;
            }
            
            if (!confirm(`هل تريد سحب ${currentUser.balance_btc} BTC إلى عنوانك: ${currentUser.bitcoin_address}؟`)) {
                return;
            }
            
            try {
                const response = await fetch('/api/developer/withdraw', {
                    method: 'POST'
                });
                
                const data = await response.json();
                
                if (data.success) {
                    showAlert('تم طلب السحب بنجاح، سيتم التحويل خلال 24 ساعة', 'success');
                    loadDeveloperEarnings();
                } else {
                    showAlert(data.error || 'فشل طلب السحب', 'error');
                }
            } catch (error) {
                showAlert('حدث خطأ في الاتصال', 'error');
                console.error('Error withdrawing earnings:', error);
            }
        }
        
        // Load admin panel
        async function loadAdminPanel() {
            try {
                const response = await fetch('/api/admin/dashboard');
                const data = await response.json();
                
                if (data.success) {
                    document.getElementById('admin-content').innerHTML = `
                        <h1><i class="fas fa-crown"></i> لوحة التحكم الإدارية</h1>
                        
                        <div class="stats-grid">
                            <div class="stat-card">
                                <div class="stat-icon"><i class="fas fa-box"></i></div>
                                <div class="stat-value">${data.stats.total_apps}</div>
                                <div class="stat-label">تطبيق</div>
                            </div>
                            <div class="stat-card">
                                <div class="stat-icon"><i class="fas fa-users"></i></div>
                                <div class="stat-value">${data.stats.total_users}</div>
                                <div class="stat-label">مستخدم</div>
                            </div>
                            <div class="stat-card">
                                <div class="stat-icon"><i class="fas fa-code"></i></div>
                                <div class="stat-value">${data.stats.total_developers}</div>
                                <div class="stat-label">مطور</div>
                            </div>
                            <div class="stat-card">
                                <div class="stat-icon"><i class="fas fa-money-bill-wave"></i></div>
                                <div class="stat-value">${data.stats.total_revenue_btc}</div>
                                <div class="stat-label">BTC إيرادات</div>
                            </div>
                        </div>
                        
                        <div class="tabs mt-20">
                            <button class="tab-btn active" onclick="showAdminTab('users')">المستخدمين</button>
                            <button class="tab-btn" onclick="showAdminTab('developers')">المطورين</button>
                            <button class="tab-btn" onclick="showAdminTab('orders')">الطلبات</button>
                            <button class="tab-btn" onclick="showAdminTab('ads')">الإعلانات</button>
                            <button class="tab-btn" onclick="showAdminTab('system')">النظام</button>
                        </div>
                        
                        <div id="admin-tab-content">
                            <!-- Tab content will be loaded here -->
                        </div>
                    `;
                    
                    // Load default tab
                    showAdminTab('users');
                }
            } catch (error) {
                console.error('Error loading admin panel:', error);
            }
        }
        
        // Show admin tab
        async function showAdminTab(tabName) {
            // Update active tab
            document.querySelectorAll('#admin-section .tab-btn').forEach(btn => {
                btn.classList.remove('active');
            });
            event.target.classList.add('active');
            
            const tabContent = document.getElementById('admin-tab-content');
            
            switch (tabName) {
                case 'users':
                    await loadAdminUsers();
                    break;
                case 'developers':
                    await loadAdminDevelopers();
                    break;
                case 'orders':
                    await loadAdminOrders();
                    break;
                case 'ads':
                    await loadAdminAds();
                    break;
                case 'system':
                    showAdminSystem();
                    break;
            }
        }
        
        // Load admin users
        async function loadAdminUsers() {
            try {
                const response = await fetch('/api/admin/users');
                const data = await response.json();
                
                if (data.success) {
                    let html = `
                        <h3><i class="fas fa-users"></i> إدارة المستخدمين</h3>
                        
                        <div class="table-container mt-20">
                            <table>
                                <thead>
                                    <tr>
                                        <th>ID</th>
                                        <th>اسم المستخدم</th>
                                        <th>البريد</th>
                                        <th>الدور</th>
                                        <th>الرصيد</th>
                                        <th>التسجيل</th>
                                        <th>آخر دخول</th>
                                        <th>خيارات</th>
                                    </tr>
                                </thead>
                                <tbody>
                    `;
                    
                    data.users.forEach(user => {
                        html += `
                            <tr>
                                <td>${user.id}</td>
                                <td>
                                    <strong>${user.username}</strong>
                                    ${user.full_name ? `<br><small>${user.full_name}</small>` : ''}
                                </td>
                                <td>${user.email}</td>
                                <td>
                                    <span class="badge ${user.role === 'admin' ? 'badge-admin' : user.role === 'developer' ? 'badge-developer' : 'badge-user'}">
                                        ${user.role === 'admin' ? 'مدير' : user.role === 'developer' ? 'مطور' : 'مستخدم'}
                                    </span>
                                </td>
                                <td>${user.balance_btc} BTC</td>
                                <td>${new Date(user.created_at).toLocaleDateString('ar-SA')}</td>
                                <td>${user.last_login ? new Date(user.last_login).toLocaleDateString('ar-SA') : 'لا'}</td>
                                <td>
                                    <button class="btn btn-info btn-sm" onclick="adminEditUser(${user.id})">
                                        <i class="fas fa-edit"></i>
                                    </button>
                                    <button class="btn btn-danger btn-sm" onclick="adminDeleteUser(${user.id})" ${user.role === 'admin' ? 'disabled' : ''}>
                                        <i class="fas fa-trash"></i>
                                    </button>
                                </td>
                            </tr>
                        `;
                    });
                    
                    html += `</tbody></table></div>`;
                    document.getElementById('admin-tab-content').innerHTML = html;
                }
            } catch (error) {
                console.error('Error loading admin users:', error);
            }
        }
        
        // Load admin developers
        async function loadAdminDevelopers() {
            try {
                const response = await fetch('/api/admin/developers');
                const data = await response.json();
                
                if (data.success) {
                    let html = `
                        <div class="d-flex justify-between align-center mb-20">
                            <h3><i class="fas fa-code"></i> إدارة المطورين</h3>
                            <div>
                                <button class="btn btn-warning" onclick="resetDevelopersBalance()">
                                    <i class="fas fa-sync"></i> تصفير جميع الأرصدة
                                </button>
                            </div>
                        </div>
                        
                        <div class="card mb-20">
                            <h4>إحصائيات الأرصدة</h4>
                            <div class="d-flex justify-between mt-10">
                                <div>
                                    <div style="font-size: 0.9rem; color: var(--light-accent);">إجمالي أرصدة BTC</div>
                                    <div style="font-size: 1.5rem; font-weight: bold; color: var(--warning);">${data.total_balance} BTC</div>
                                </div>
                                <div>
                                    <div style="font-size: 0.9rem; color: var(--light-accent);">إجمالي أرصدة الإعلانات</div>
                                    <div style="font-size: 1.5rem; font-weight: bold; color: var(--success);">$${data.total_ads_balance}</div>
                                </div>
                            </div>
                        </div>
                        
                        <div class="table-container">
                            <table>
                                <thead>
                                    <tr>
                                        <th>المطور</th>
                                        <th>عنوان Bitcoin</th>
                                        <th>رصيد BTC</th>
                                        <th>رصيد إعلانات</th>
                                        <th>إجمالي الأرباح</th>
                                        <th>عدد التطبيقات</th>
                                        <th>المبيعات</th>
                                        <th>خيارات</th>
                                    </tr>
                                </thead>
                                <tbody>
                    `;
                    
                    data.developers.forEach(dev => {
                        html += `
                            <tr>
                                <td>
                                    <strong>${dev.username}</strong><br>
                                    <small>${dev.email}</small>
                                </td>
                                <td style="font-family: monospace; font-size: 0.8rem;">${dev.bitcoin_address || 'غير محدد'}</td>
                                <td style="color: var(--warning); font-weight: bold;">${dev.balance_btc} BTC</td>
                                <td>$${dev.ads_balance_usd}</td>
                                <td>${dev.total_earned_btc} BTC</td>
                                <td>${dev.apps_count}</td>
                                <td>${dev.total_sales}</td>
                                <td>
                                    <button class="btn btn-success btn-sm" onclick="adminPayDeveloper(${dev.id})" ${dev.balance_btc <= 0 ? 'disabled' : ''}>
                                        <i class="fas fa-money-check"></i>
                                    </button>
                                </td>
                            </tr>
                        `;
                    });
                    
                    html += `</tbody></table></div>`;
                    document.getElementById('admin-tab-content').innerHTML = html;
                }
            } catch (error) {
                console.error('Error loading admin developers:', error);
            }
        }
        
        // Load admin orders
        async function loadAdminOrders() {
            try {
                const response = await fetch('/api/admin/orders');
                const data = await response.json();
                
                if (data.success) {
                    let html = `
                        <h3><i class="fas fa-receipt"></i> جميع الطلبات</h3>
                        
                        <div class="table-container mt-20">
                            <table>
                                <thead>
                                    <tr>
                                        <th>رقم الطلب</th>
                                        <th>المستخدم</th>
                                        <th>التطبيق</th>
                                        <th>المبلغ</th>
                                        <th>الحالة</th>
                                        <th>التأكيدات</th>
                                        <th>التاريخ</th>
                                        <th>خيارات</th>
                                    </tr>
                                </thead>
                                <tbody>
                    `;
                    
                    data.orders.forEach(order => {
                        const statusColor = order.status === 'confirmed' ? 'badge-success' : 
                                          order.status === 'paid' ? 'badge-warning' : 
                                          order.status === 'pending' ? 'badge-info' : 'badge-danger';
                        const statusText = order.status === 'confirmed' ? 'مؤكد' :
                                          order.status === 'paid' ? 'مدفوع' :
                                          order.status === 'pending' ? 'قيد الانتظار' : 'منتهي';
                        
                        html += `
                            <tr>
                                <td>#${order.id}</td>
                                <td>${order.username}</td>
                                <td>${order.app_name}</td>
                                <td>${order.amount_btc} BTC</td>
                                <td><span class="badge ${statusColor}">${statusText}</span></td>
                                <td>${order.confirmations}/${order.required_confirmations}</td>
                                <td>${new Date(order.created_at).toLocaleDateString('ar-SA')}</td>
                                <td>
                                    <button class="btn btn-info btn-sm" onclick="adminViewOrder(${order.id})">
                                        <i class="fas fa-eye"></i>
                                    </button>
                                    ${order.status === 'pending' ? `
                                        <button class="btn btn-danger btn-sm" onclick="adminCancelOrder(${order.id})">
                                            <i class="fas fa-times"></i>
                                        </button>
                                    ` : ''}
                                </td>
                            </tr>
                        `;
                    });
                    
                    html += `</tbody></table></div>`;
                    document.getElementById('admin-tab-content').innerHTML = html;
                }
            } catch (error) {
                console.error('Error loading admin orders:', error);
            }
        }
        
        // Load admin ads
        async function loadAdminAds() {
            try {
                const response = await fetch('/api/admin/ads');
                const data = await response.json();
                
                if (data.success) {
                    let html = `
                        <h3><i class="fas fa-bullhorn"></i> جميع الإعلانات</h3>
                        
                        <div class="table-container mt-20">
                            <table>
                                <thead>
                                    <tr>
                                        <th>المطور</th>
                                        <th>التطبيق</th>
                                        <th>الميزانية</th>
                                        <th>المصروف</th>
                                        <th>النقرات</th>
                                        <th>المشاهدات</th>
                                        <th>الحالة</th>
                                        <th>تاريخ البدء</th>
                                        <th>تاريخ الانتهاء</th>
                                    </tr>
                                </thead>
                                <tbody>
                    `;
                    
                    data.ads.forEach(ad => {
                        html += `
                            <tr>
                                <td>${ad.developer_name}</td>
                                <td>${ad.app_name}</td>
                                <td>$${ad.budget_usd}</td>
                                <td>$${ad.spent_usd}</td>
                                <td>${ad.clicks}</td>
                                <td>${ad.impressions}</td>
                                <td>
                                    <span class="badge ${ad.status === 'active' ? 'badge-success' : 'badge-danger'}">
                                        ${ad.status === 'active' ? 'نشط' : 'منتهي'}
                                    </span>
                                </td>
                                <td>${new Date(ad.start_date).toLocaleDateString('ar-SA')}</td>
                                <td>${ad.end_date ? new Date(ad.end_date).toLocaleDateString('ar-SA') : 'لا نهائي'}</td>
                            </tr>
                        `;
                    });
                    
                    html += `</tbody></table></div>`;
                    document.getElementById('admin-tab-content').innerHTML = html;
                }
            } catch (error) {
                console.error('Error loading admin ads:', error);
            }
        }
        
        // Show admin system
        function showAdminSystem() {
            document.getElementById('admin-tab-content').innerHTML = `
                <div class="card">
                    <h3><i class="fas fa-cogs"></i> إعدادات النظام</h3>
                    
                    <div style="margin-top: 20px;">
                        <div class="form-group">
                            <label class="form-label">عنوان Bitcoin للمتجر</label>
                            <input type="text" class="form-input" id="system-bitcoin" value="${config.STORE_BITCOIN_ADDRESS}">
                        </div>
                        
                        <div class="form-group">
                            <label class="form-label">عمولة المنصة (%)</label>
                            <input type="number" class="form-input" id="system-commission" value="${config.STORE_COMMISSION * 100}" min="0" max="100" step="0.1">
                        </div>
                        
                        <div class="form-group">
                            <label class="form-label">سعر النقرة للإعلانات ($)</label>
                            <input type="number" class="form-input" id="system-cpc" value="${config.ADS_COST_PER_CLICK}" step="0.001" min="0.001">
                        </div>
                        
                        <div class="form-group">
                            <label class="form-label">سعر اليوم المميز ($)</label>
                            <input type="number" class="form-input" id="system-cpd" value="${config.ADS_COST_PER_DAY}" step="0.01" min="0.01">
                        </div>
                        
                        <div class="alert alert-warning">
                            <i class="fas fa-exclamation-triangle"></i>
                            <span>التغييرات هنا ستؤثر على الإعدادات الحالية وتحتاج إعادة تشغيل التطبيق</span>
                        </div>
                        
                        <button class="btn btn-success" onclick="saveSystemSettings()">
                            <i class="fas fa-save"></i> حفظ الإعدادات
                        </button>
                    </div>
                </div>
                
                <div class="card mt-20">
                    <h3><i class="fas fa-tools"></i> أدوات النظام</h3>
                    
                    <div style="margin-top: 20px;">
                        <div class="d-flex gap-10">
                            <button class="btn btn-danger" onclick="clearAllData()">
                                <i class="fas fa-trash"></i> مسح جميع البيانات
                            </button>
                            
                            <button class="btn btn-warning" onclick="backupDatabase()">
                                <i class="fas fa-download"></i> نسخ احتياطي للقاعدة
                            </button>
                            
                            <button class="btn btn-info" onclick="viewLogs()">
                                <i class="fas fa-file-alt"></i> عرض السجلات
                            </button>
                        </div>
                    </div>
                </div>
            `;
        }
        
        // Reset developers balance
        async function resetDevelopersBalance() {
            if (!confirm('هل أنت متأكد من تصفير جميع أرصدة المطورين؟ لا يمكن التراجع عن هذا الإجراء.')) {
                return;
            }
            
            try {
                const response = await fetch('/api/admin/reset-balances', {
                    method: 'POST'
                });
                
                const data = await response.json();
                
                if (data.success) {
                    showAlert(`تم تصفير ${data.count} حساب مطور`, 'success');
                    loadAdminDevelopers();
                } else {
                    showAlert(data.error || 'فشل تصفير الأرصدة', 'error');
                }
            } catch (error) {
                showAlert('حدث خطأ في الاتصال', 'error');
                console.error('Error resetting balances:', error);
            }
        }
        
        // Pay developer
        async function adminPayDeveloper(developerId) {
            try {
                const response = await fetch(`/api/admin/pay-developer/${developerId}`, {
                    method: 'POST'
                });
                
                const data = await response.json();
                
                if (data.success) {
                    showAlert('تم تحويل الأرباح إلى المطور', 'success');
                    loadAdminDevelopers();
                } else {
                    showAlert(data.error || 'فشل تحويل الأرباح', 'error');
                }
            } catch (error) {
                showAlert('حدث خطأ في الاتصال', 'error');
                console.error('Error paying developer:', error);
            }
        }
        
        // Show alert
        function showAlert(message, type, element = null) {
            const alertDiv = element || createAlertElement();
            
            alertDiv.className = `alert alert-${type}`;
            alertDiv.innerHTML = `
                <i class="fas fa-${type === 'success' ? 'check-circle' : type === 'error' ? 'exclamation-circle' : type === 'warning' ? 'exclamation-triangle' : 'info-circle'}"></i>
                <span>${message}</span>
            `;
            
            alertDiv.style.display = 'flex';
            
            if (!element) {
                // Add to body if no element specified
                document.body.appendChild(alertDiv);
                
                // Remove after 5 seconds
                setTimeout(() => {
                    if (alertDiv.parentNode) {
                        alertDiv.parentNode.removeChild(alertDiv);
                    }
                }, 5000);
            }
        }
        
        // Create alert element
        function createAlertElement() {
            const alertDiv = document.createElement('div');
            alertDiv.style.cssText = `
                position: fixed;
                top: 20px;
                right: 20px;
                z-index: 10000;
                min-width: 300px;
                max-width: 500px;
            `;
            return alertDiv;
        }
        
        // Update Bitcoin price
        async function updateBitcoinPrice() {
            try {
                const response = await fetch('/api/bitcoin/price');
                const data = await response.json();
                
                if (data.success) {
                    document.getElementById('btc-price').textContent = `$${data.price.toFixed(2)}`;
                }
            } catch (error) {
                console.error('Error updating Bitcoin price:', error);
            }
        }
        
        // Update Bitcoin price every 5 minutes
        setInterval(updateBitcoinPrice, 300000);
    </script>
</body>
</html>
'''

# ========== Routes ==========

@app.route('/')
def index():
    """الصفحة الرئيسية"""
    return render_template_string(HTML_TEMPLATE, config=config, bitcoin_payment=bitcoin_payment)

# ========== User Routes ==========

@app.route('/api/user/register', methods=['POST'])
def api_register():
    """تسجيل مستخدم جديد"""
    try:
        data = request.json
        
        username = data.get('username')
        email = data.get('email')
        password = data.get('password')
        full_name = data.get('full_name')
        bitcoin_address = data.get('bitcoin_address')
        
        if not all([username, email, password]):
            return jsonify({'success': False, 'error': 'جميع الحقول مطلوبة'}), 400
        
        user_id = db.register_user(username, password, email, full_name, 'user', bitcoin_address)
        
        return jsonify({
            'success': True,
            'message': 'تم إنشاء الحساب بنجاح',
            'user_id': user_id
        })
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 400

@app.route('/api/user/login', methods=['POST'])
def api_login():
    """تسجيل الدخول"""
    try:
        data = request.json
        
        username = data.get('username')
        password = data.get('password')
        
        if not all([username, password]):
            return jsonify({'success': False, 'error': 'اسم المستخدم وكلمة المرور مطلوبان'}), 400
        
        user = db.authenticate_user(username, password)
        
        if user:
            session['user_id'] = user['id']
            return jsonify({
                'success': True,
                'message': 'تم تسجيل الدخول بنجاح',
                'user': {
                    'id': user['id'],
                    'username': user['username'],
                    'email': user['email'],
                    'role': user['role'],
                    'full_name': user['full_name'],
                    'bitcoin_address': user['bitcoin_address'],
                    'balance_btc': user['balance_btc'],
                    'ads_balance_usd': user['ads_balance_usd']
                }
            })
        
        return jsonify({'success': False, 'error': 'اسم المستخدم أو كلمة المرور غير صحيحة'}), 401
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 400

@app.route('/api/user/logout', methods=['POST'])
def api_logout():
    """تسجيل الخروج"""
    session.pop('user_id', None)
    return jsonify({'success': True, 'message': 'تم تسجيل الخروج بنجاح'})

@app.route('/api/user/me', methods=['GET'])
@login_required
def api_get_user():
    """جلب بيانات المستخدم الحالي"""
    user = db.get_user(session['user_id'])
    if user:
        return jsonify({
            'success': True,
            'user': {
                'id': user['id'],
                'username': user['username'],
                'email': user['email'],
                'role': user['role'],
                'full_name': user['full_name'],
                'bitcoin_address': user['bitcoin_address'],
                'balance_btc': user['balance_btc'],
                'ads_balance_usd': user['ads_balance_usd'],
                'total_earned_btc': user['total_earned_btc'],
                'total_spent_ads_usd': user['total_spent_ads_usd'],
                'created_at': user['created_at'],
                'last_login': user['last_login']
            }
        })
    return jsonify({'success': False, 'error': 'المستخدم غير موجود'}), 404

@app.route('/api/user/profile', methods=['PUT'])
@login_required
def api_update_profile():
    """تحديث بيانات المستخدم"""
    try:
        data = request.json
        db.update_user_profile(session['user_id'], data)
        
        # Get updated user
        user = db.get_user(session['user_id'])
        
        return jsonify({
            'success': True,
            'message': 'تم تحديث الملف الشخصي بنجاح',
            'user': user
        })
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 400

@app.route('/api/user/upgrade', methods=['POST'])
@login_required
def api_upgrade_to_developer():
    """ترقية المستخدم إلى مطور"""
    try:
        user = db.get_user(session['user_id'])
        
        if user['role'] != 'user':
            return jsonify({'success': False, 'error': 'الحساب بالفعل مطور أو إدمن'}), 400
        
        db.upgrade_to_developer(session['user_id'], user.get('bitcoin_address'))
        
        return jsonify({
            'success': True,
            'message': 'تم ترقية حسابك إلى مطور بنجاح'
        })
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 400

@app.route('/api/user/orders', methods=['GET'])
@login_required
def api_get_user_orders():
    """جلب طلبات المستخدم"""
    orders = db.get_user_orders(session['user_id'])
    return jsonify({'success': True, 'orders': orders})

@app.route('/api/user/notifications', methods=['GET'])
@login_required
def api_get_user_notifications():
    """جلب إشعارات المستخدم"""
    notifications = db.get_user_notifications(session['user_id'])
    return jsonify({'success': True, 'notifications': notifications})

@app.route('/api/user/notifications/<int:notification_id>/read', methods=['POST'])
@login_required
def api_mark_notification_read(notification_id):
    """تحديد إشعار كمقروء"""
    db.mark_notification_read(notification_id)
    return jsonify({'success': True})

# ========== App Routes ==========

@app.route('/api/apps', methods=['GET'])
def api_get_apps():
    """جلب جميع التطبيقات"""
    category = request.args.get('category')
    search = request.args.get('search')
    featured = request.args.get('featured', 'false').lower() == 'true'
    
    apps = db.get_apps(category, search, featured)
    return jsonify({'success': True, 'apps': apps})

@app.route('/api/apps/<int:app_id>', methods=['GET'])
def api_get_app(app_id):
    """جلب تطبيق محدد"""
    app = db.get_app(app_id)
    if app:
        return jsonify({'success': True, 'app': app})
    return jsonify({'success': False, 'error': 'التطبيق غير موجود'}), 404

@app.route('/api/apps/<int:app_id>/download/<download_code>', methods=['GET'])
def api_download_app(app_id, download_code):
    """تحميل التطبيق"""
    try:
        order = db.get_order_by_download_code(app_id, download_code)
        if not order:
            return jsonify({'success': False, 'error': 'كود التحميل غير صالح'}), 404
        
        app = db.get_app(app_id)
        if not app:
            return jsonify({'success': False, 'error': 'التطبيق غير موجود'}), 404
        
        file_path = os.path.join(app.config['UPLOAD_FOLDER'], 'apps', app['file_name'])
        
        if not os.path.exists(file_path):
            return jsonify({'success': False, 'error': 'ملف التطبيق غير موجود'}), 404
        
        return send_file(file_path, as_attachment=True, download_name=app['file_name'])
        
    except Exception as e:
        logger.error(f"❌ خطأ في تحميل التطبيق: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

# ========== Developer Routes ==========

@app.route('/api/developer/dashboard', methods=['GET'])
@developer_required
def api_developer_dashboard():
    """لوحة تحكم المطور"""
    user = db.get_user(session['user_id'])
    
    # Get developer stats
    cursor = db.conn.cursor()
    cursor.execute('SELECT COUNT(*) as apps_count FROM apps WHERE developer_id = ? AND is_active = 1', (user['id'],))
    apps_count = cursor.fetchone()['apps_count']
    
    cursor.execute('SELECT SUM(sales) as total_sales FROM apps WHERE developer_id = ?', (user['id'],))
    total_sales = cursor.fetchone()['total_sales'] or 0
    
    return jsonify({
        'success': True,
        'stats': {
            'apps_count': apps_count,
            'total_sales': total_sales,
            'balance_btc': user['balance_btc'],
            'ads_balance_usd': user['ads_balance_usd']
        }
    })

@app.route('/api/developer/apps', methods=['GET'])
@developer_required
def api_get_developer_apps():
    """جلب تطبيقات المطور"""
    cursor = db.conn.cursor()
    cursor.execute('SELECT * FROM apps WHERE developer_id = ? ORDER BY created_at DESC', (session['user_id'],))
    apps = [dict(row) for row in cursor.fetchall()]
    return jsonify({'success': True, 'apps': apps})

@app.route('/api/developer/apps', methods=['POST'])
@developer_required
def api_add_app():
    """إضافة تطبيق جديد"""
    try:
        # Check if user is developer
        user = db.get_user(session['user_id'])
        if user['role'] not in ['developer', 'admin']:
            return jsonify({'success': False, 'error': 'يجب أن تكون مطوراً'}), 403
        
        # Get form data
        name = request.form.get('name')
        description = request.form.get('description')
        price_btc = float(request.form.get('price_btc'))
        category = request.form.get('category')
        
        if not all([name, description, price_btc, category]):
            return jsonify({'success': False, 'error': 'جميع الحقول مطلوبة'}), 400
        
        # Check file
        if 'file' not in request.files:
            return jsonify({'success': False, 'error': 'ملف التطبيق مطلوب'}), 400
        
        file = request.files['file']
        if file.filename == '':
            return jsonify({'success': False, 'error': 'لم يتم اختيار ملف'}), 400
        
        # Validate file extension
        if not file.filename.endswith('.zip'):
            return jsonify({'success': False, 'error': 'يجب أن يكون الملف بصيغة ZIP'}), 400
        
        # Save file
        filename = f"{int(time.time())}_{secrets.token_hex(8)}_{file.filename}"
        file_path = os.path.join(app.config['UPLOAD_FOLDER'], 'apps', filename)
        file.save(file_path)
        
        # Add to database
        app_id = db.add_app(session['user_id'], name, description, price_btc, filename, category)
        
        if app_id:
            return jsonify({
                'success': True,
                'message': 'تم إضافة التطبيق بنجاح',
                'app_id': app_id
            })
        
        return jsonify({'success': False, 'error': 'فشل إضافة التطبيق'}), 500
        
    except Exception as e:
        logger.error(f"❌ خطأ في إضافة التطبيق: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/developer/apps/<int:app_id>', methods=['PUT'])
@developer_required
def api_update_app(app_id):
    """تحديث تطبيق"""
    try:
        data = request.json
        
        db.update_app(app_id, session['user_id'], data)
        
        return jsonify({
            'success': True,
            'message': 'تم تحديث التطبيق بنجاح'
        })
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 400

@app.route('/api/developer/apps/<int:app_id>', methods=['DELETE'])
@developer_required
def api_delete_app(app_id):
    """حذف تطبيق"""
    try:
        db.delete_app(app_id, session['user_id'])
        return jsonify({'success': True, 'message': 'تم حذف التطبيق بنجاح'})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 400

@app.route('/api/developer/ads', methods=['GET'])
@developer_required
def api_get_developer_ads():
    """جلب إعلانات المطور"""
    ads = db.get_developer_ads(session['user_id'])
    return jsonify({'success': True, 'ads': ads})

@app.route('/api/developer/ads', methods=['POST'])
@developer_required
def api_create_ad():
    """إنشاء إعلان جديد"""
    try:
        data = request.json
        
        app_id = data.get('app_id')
        budget_usd = float(data.get('budget_usd'))
        days = data.get('days')
        
        if not all([app_id, budget_usd]):
            return jsonify({'success': False, 'error': 'جميع الحقول مطلوبة'}), 400
        
        ad_id = db.create_advertisement(session['user_id'], app_id, budget_usd, days)
        
        return jsonify({
            'success': True,
            'message': 'تم إنشاء الإعلان بنجاح',
            'ad_id': ad_id
        })
        
    except Exception as e:
        logger.error(f"❌ خطأ في إنشاء الإعلان: {e}")
        return jsonify({'success': False, 'error': str(e)}), 400

@app.route('/api/developer/earnings', methods=['GET'])
@developer_required
def api_get_developer_earnings():
    """جلب أرباح المطور"""
    user = db.get_user(session['user_id'])
    
    # Get transactions
    cursor = db.conn.cursor()
    cursor.execute('''
        SELECT * FROM developer_earnings 
        WHERE developer_id = ? 
        ORDER BY created_at DESC
    ''', (session['user_id'],))
    transactions = [dict(row) for row in cursor.fetchall()]
    
    return jsonify({
        'success': True,
        'balance': user['balance_btc'],
        'transactions': transactions
    })

@app.route('/api/developer/withdraw', methods=['POST'])
@developer_required
def api_withdraw_earnings():
    """سحب الأرباح"""
    try:
        user = db.get_user(session['user_id'])
        
        if user['balance_btc'] <= 0:
            return jsonify({'success': False, 'error': 'لا يوجد رصيد لسحبه'}), 400
        
        if not user['bitcoin_address']:
            return jsonify({'success': False, 'error': 'يجب إضافة عنوان Bitcoin أولاً'}), 400
        
        # In a real implementation, you would:
        # 1. Create a Bitcoin transaction
        # 2. Update user balance
        # 3. Record the withdrawal
        
        # For now, just reset the balance
        cursor = db.conn.cursor()
        cursor.execute('UPDATE users SET balance_btc = 0 WHERE id = ?', (session['user_id'],))
        db.conn.commit()
        
        db.create_notification(session['user_id'], 'طلب سحب', 
                              f'تم تقديم طلب سحب بقيمة {user["balance_btc"]} BTC. سيتم التحويل خلال 24 ساعة.', 'success')
        
        return jsonify({
            'success': True,
            'message': 'تم تقديم طلب السحب بنجاح',
            'amount': user['balance_btc']
        })
        
    except Exception as e:
        logger.error(f"❌ خطأ في سحب الأرباح: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

# ========== Payment Routes ==========

@app.route('/api/payment/create/<int:app_id>', methods=['POST'])
@login_required
def api_create_payment(app_id):
    """إنشاء طلب دفع"""
    try:
        # Get app
        app = db.get_app(app_id)
        if not app:
            return jsonify({'success': False, 'error': 'التطبيق غير موجود'}), 404
        
        # Create payment request
        payment_data = bitcoin_payment.create_payment_request(
            app['price_btc'],
            description=f'شراء تطبيق {app["name"]}'
        )
        
        if not payment_data['success']:
            return jsonify({'success': False, 'error': payment_data['error']}), 400
        
        # Generate download code
        download_code = secrets.token_hex(16)
        
        # Create order
        order_id = db.create_order(
            session['user_id'],
            app_id,
            app['price_btc'],
            payment_data['payment_id'],
            download_code
        )
        
        if not order_id:
            return jsonify({'success': False, 'error': 'فشل إنشاء الطلب'}), 500
        
        payment_data['download_code'] = download_code
        
        return jsonify({
            'success': True,
            'payment': payment_data,
            'order_id': order_id
        })
        
    except Exception as e:
        logger.error(f"❌ خطأ في إنشاء الدفع: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/payment/status/<payment_id>', methods=['GET'])
@login_required
def api_check_payment_status(payment_id):
    """التحقق من حالة الدفع"""
    try:
        order = db.get_order_by_payment_id(payment_id)
        
        if not order:
            return jsonify({'success': False, 'error': 'الطلب غير موجود'}), 404
        
        # Verify payment on blockchain
        payment_result = bitcoin_payment.verify_payment(
            config.STORE_BITCOIN_ADDRESS,
            order['amount_btc'],
            datetime.fromisoformat(order['created_at'].replace('Z', '+00:00'))
        )
        
        if not payment_result['success']:
            return jsonify({'success': False, 'error': payment_result['error']}), 500
        
        # Update order status if needed
        if payment_result['paid'] and order['status'] == 'pending':
            if payment_result['confirmed']:
                db.update_order_status(payment_id, 'confirmed', 
                                     payment_result.get('tx_hash'), 
                                     payment_result.get('confirmations'))
            else:
                db.update_order_status(payment_id, 'paid', 
                                     payment_result.get('tx_hash'), 
                                     payment_result.get('confirmations'))
        
        # Check if order expired
        order_time = datetime.fromisoformat(order['created_at'].replace('Z', '+00:00'))
        if datetime.now() - order_time > timedelta(hours=config.PAYMENT_TIMEOUT_HOURS):
            if order['status'] == 'pending':
                db.update_order_status(payment_id, 'expired')
        
        # Get updated order
        order = db.get_order_by_payment_id(payment_id)
        
        return jsonify({
            'success': True,
            'payment': {
                'paid': payment_result['paid'],
                'confirmed': payment_result.get('confirmed', False),
                'message': payment_result['message'],
                'amount_received': payment_result.get('amount_received', 0),
                'confirmations': payment_result.get('confirmations', 0)
            },
            'order': order
        })
        
    except Exception as e:
        logger.error(f"❌ خطأ في التحقق من حالة الدفع: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

# ========== Admin Routes ==========

@app.route('/api/admin/dashboard', methods=['GET'])
@admin_required
def api_admin_dashboard():
    """لوحة تحكم الإدمن"""
    stats = db.get_stats()
    return jsonify({'success': True, 'stats': stats})

@app.route('/api/admin/users', methods=['GET'])
@admin_required
def api_get_all_users():
    """جلب جميع المستخدمين"""
    users = db.get_all_users()
    return jsonify({'success': True, 'users': users})

@app.route('/api/admin/developers', methods=['GET'])
@admin_required
def api_get_all_developers():
    """جلب جميع المطورين"""
    result = db.get_developers_balance()
    return jsonify({'success': True, **result})

@app.route('/api/admin/orders', methods=['GET'])
@admin_required
def api_get_all_orders():
    """جلب جميع الطلبات"""
    orders = db.get_all_orders()
    return jsonify({'success': True, 'orders': orders})

@app.route('/api/admin/ads', methods=['GET'])
@admin_required
def api_get_all_ads():
    """جلب جميع الإعلانات"""
    ads = db.get_all_ads()
    return jsonify({'success': True, 'ads': ads})

@app.route('/api/admin/reset-balances', methods=['POST'])
@admin_required
def api_reset_developers_balance():
    """تصفير أرصدة المطورين"""
    count = db.reset_developers_balance()
    return jsonify({
        'success': True,
        'message': f'تم تصفير {count} حساب',
        'count': count
    })

# ========== Stats Routes ==========

@app.route('/api/stats', methods=['GET'])
def api_get_stats():
    """جلب إحصائيات المنصة"""
    stats = db.get_stats()
    return jsonify({'success': True, 'stats': stats})

# ========== Bitcoin Routes ==========

@app.route('/api/bitcoin/price', methods=['GET'])
def api_get_bitcoin_price():
    """جلب سعر Bitcoin الحالي"""
    bitcoin_payment.update_price()
    return jsonify({
        'success': True,
        'price': bitcoin_payment.btc_price,
        'last_update': bitcoin_payment.last_price_update.isoformat()
    })

# ========== Ad Click Tracking ==========

@app.route('/api/ads/click/<int:ad_id>', methods=['POST'])
def api_record_ad_click(ad_id):
    """تسجيل نقرة على الإعلان"""
    try:
        db.record_ad_click(ad_id)
        return jsonify({'success': True, 'message': 'تم تسجيل النقرة'})
    except Exception as e:
        logger.error(f"❌ خطأ في تسجيل النقرة: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

# ========== Main Entry Point ==========

if __name__ == '__main__':
    print("\n" + "="*50)
    print("🚀 YST STORE - منصة التطبيقات العربية")
    print("="*50)
    print(f"📁 الموقع: http://{config.HOST}:{config.PORT}")
    print("👤 حساب الإدمن الافتراضي:")
    print("   🔑 اسم المستخدم: admin")
    print("   🔑 كلمة المرور: admin123")
    print("="*50)
    print("⚡ جاري تشغيل السيرفر...\n")
    
    # Start the server
    app.run(
        host=config.HOST,
        port=config.PORT,
        debug=config.DEBUG,
        threaded=True
    )
