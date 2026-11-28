import streamlit as st
import pandas as pd
from sqlalchemy import create_engine, text
from datetime import datetime, timedelta
import io, base64
from PIL import Image

st.set_page_config(page_title="AYILDIZ Sürü Yönetimi", page_icon="🐄", layout="wide")

db_sifre = st.secrets["DB_SIFRE"]
uygulama_sifre = st.secrets["UYGULAMA_SIFRESI"]
sunucu = "aws-0-eu-central-1." + "pooler.supabase.com:6543/postgres"
DATABASE_URL = f"postgresql://postgres.ltehqwfizdwdppbkyphm:{db_sifre}@{sunucu}"

@st.cache_resource
def get_engine():
    return create_engine(DATABASE_URL, pool_pre_ping=True)

engine = get_engine()

def init_db():
    with engine.begin() as conn:
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS kullanicilar (
                kullanici_adi TEXT PRIMARY KEY,
                sifre TEXT,
                rol TEXT
            )
        """))
        conn.execute(text("""
            INSERT INTO kullanicilar (kullanici_adi, sifre, rol)
            VALUES ('admin', :s, 'Yönetici')
            ON CONFLICT (kullanici_adi) DO UPDATE SET sifre=:s
        """), {"s": uygulama_sifre})

        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS hayvanlar (
                kupe_no TEXT PRIMARY KEY,
                irk TEXT,
                cinsiyet TEXT,
                grup TEXT,
                padok TEXT,
                dogum_tarihi TEXT,
                anne_kupe TEXT,
                baba_kupe TEXT,
                laktasyon INTEGER DEFAULT 0,
                notlar TEXT,
                foto_base64 TEXT,
                durum TEXT DEFAULT 'Aktif',
                ekleyen TEXT
            )
        """))
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS ureme (
                id SERIAL PRIMARY KEY,
                kupe_no TEXT,
                tohumlama_tarihi TEXT,
                boga_kodu TEXT,
                gebelik_durumu TEXT,
                kontrol_21_gun TEXT,
                kuruya_cikis TEXT,
                tahmini_dogum TEXT,
                ekleyen TEXT
            )
        """))
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS tartim (
                id SERIAL PRIMARY KEY,
                kupe_no TEXT,
                tarih TEXT,
                agirlik REAL,
                gcaa REAL,
                ekleyen TEXT
            )
        """))
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS sut (
                id SERIAL PRIMARY KEY,
                kupe_no TEXT,
                tarih TEXT,
                sabah REAL,
                aksam REAL,
                toplam REAL,
                ekleyen TEXT
            )
        """))
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS saglik (
                id SERIAL PRIMARY KEY,
                kupe_no TEXT,
                tarih TEXT,
                islem_turu TEXT,
                ilac_adi TEXT,
                arinma_bitis TEXT,
                hatirlatma_tarihi TEXT,
                ekleyen TEXT
            )
        """))
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS yem_stok (
                id SERIAL PRIMARY KEY,
                tarih TEXT,
                yem_adi TEXT,
                islem TEXT,
                miktar_kg REAL,
                birim_fiyat REAL,
                ekleyen TEXT
            )
        """))
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS finans (
                id SERIAL PRIMARY KEY,
                tarih TEXT,
                tur TEXT,
                kategori TEXT,
                tutar REAL,
                aciklama TEXT,
                ekleyen TEXT
            )
        """))

try:
    init_db()
except Exception as e:
    st.error(f"Veritabanı bağlantı hatası: {e}")
    st.stop()

if "aktif_kullanici" not in st.session_state:
    st.session_state.aktif_kullanici = None

if not st.session_state.aktif_kullanici:
    st.title("🔒 AYILDIZ Çiftlik Sürü Yönetimi")
    with st.form("giris_form"):
        k_adi = st.text_input("Kullanıcı Adı", value="admin")
        k_sifre = st.text_input("Şifre", type="password")
        if st.form_submit_button("Sisteme Giriş Yap"):
            df_u = pd.read_sql(text("SELECT * FROM kullanicilar WHERE kullanici_adi=:u AND sifre=:s"), engine, params={"u": k_adi.strip(), "s": k_sifre.strip()})
            if not df_u.empty:
                st.session_state.aktif_kullanici = df_u.iloc[0]["kullanici_adi"]
                st.session_state.aktif_rol = df_u.iloc[0]["rol"]
                st.rerun()
            else:
                st.error("Kullanıcı adı veya şifre hatalı!")
    st.stop()

def resmi_kucult(uploaded_file):
    if uploaded_file is None:
        return None
    img = Image.open(uploaded_file).convert("RGB")
    img.thumbnail((500, 500))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=75)
    return base64.b64encode(buf.getvalue()).decode()

st.sidebar.title("🐄 AYILDIZ Sürü Paneli")
st.sidebar.caption(f"👤 {st.session_state.aktif_kullanici} ({st.session_state.aktif_rol})")
if st.sidebar.button("🚪 Çıkış Yap"):
    st.session_state.aktif_kullanici = None
    st.rerun()

menu = st.sidebar.radio("Menü:", [
    "📊 Özet & Alarmlar",
    "🐮 Hayvan Kartları & Foto",
    "🥛 Süt & Üreme",
    "⚖️ Besi Tartım & GCAA",
    "💉 Sağlık & Arınma Süresi",
    "🌾 Yem Stok & Rasyon",
    "💰 Gelir - Gider",
    "👥 Kullanıcılar & Excel"
])

if menu == "📊 Özet & Alarmlar":
    st.title("📊 İşletme Özeti ve Günlük Uyarılar")
    df_h = pd.read_sql("SELECT * FROM hayvanlar WHERE durum='Aktif'", engine)
    df_s = pd.read_sql("SELECT * FROM sut", engine)
    df_u = pd.read_sql("SELECT * FROM ureme", engine)
    df_sag = pd.read_sql("SELECT * FROM saglik", engine)

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Toplam Hayvan", len(df_h))
    c2.metric("Süt Sürüsü", len(df_h[df_h["grup"] == "Süt"]) if not df_h.empty else 0)
    c3.metric("Besi Sürüsü", len(df_h[df_h["grup"] == "Besi"]) if not df_h.empty else 0)
    bugun_str = datetime.now().strftime("%Y-%m-%d")
    bugun_sut = df_s[df_s["tarih"] == bugun_str]["toplam"].sum() if not df_s.empty else 0
    c4.metric("Bugünkü Süt", f"{bugun_sut:.1f} Lt")

    st.subheader("🚨 Yaklaşan Uyarılar ve Arınma Süreleri")
    bugun = datetime.now().date()
    onbes = bugun + timedelta(days=15)
    uyari = False

    if not df_u.empty:
        for _, r in df_u.iterrows():
            if r["kontrol_21_gun"]:
                k21 = datetime.strptime(r["kontrol_21_gun"], "%Y-%m-%d").date()
                if bugun <= k21 <= onbes:
                    st.info(f"🔎 **21. Gün Kızgınlık Kontrolü:** `{r['kupe_no']}` ({r['kontrol_21_gun']})")
                    uyari = True
            if r["kuruya_cikis"]:
                kd = datetime.strptime(r["kuruya_cikis"], "%Y-%m-%d").date()
                if bugun <= kd <= onbes:
                    st.warning(f"🟡 **Kuruya Çıkarma:** `{r['kupe_no']}` ({r['kuruya_cikis']})")
                    uyari = True
            if r["tahmini_dogum"]:
                td = datetime.strptime(r["tahmini_dogum"], "%Y-%m-%d").date()
                if bugun <= td <= onbes:
                    st.error(f"🔴 **Yaklaşan Doğum:** `{r['kupe_no']}` ({r['tahmini_dogum']})")
                    uyari = True

    if not df_sag.empty:
        for _, r in df_sag.iterrows():
            if r["arinma_bitis"]:
                ab = datetime.strptime(r["arinma_bitis"], "%Y-%m-%d").date()
                if bugun <= ab:
                    st.error(f"⛔ **İLAÇ ARINMA SÜRESİ DEVAM EDİYOR:** `{r['kupe_no']}` ({r['ilac_adi']}) - Bitiş: **{r['arinma_bitis']}** (Sütünü tanka karıştırmayın / kesime göndermeyin!)")
                    uyari = True
            if r["hatirlatma_tarihi"]:
                ht = datetime.strptime(r["hatirlatma_tarihi"], "%Y-%m-%d").date()
                if bugun <= ht <= onbes:
                    st.info(f"💉 **Aşı/Kontrol Hatırlatma:** `{r['kupe_no']}` - {r['islem_turu']} ({r['hatirlatma_tarihi']})")
                    uyari = True

    if not uyari:
        st.success("✅ Bugün için kritik bir uyarı bulunmuyor.")

    if not df_s.empty:
        st.subheader("📈 Günlük Süt Üretim Grafiği")
        gunluk = df_s.groupby("tarih")["toplam"].sum()
        st.bar_chart(gunluk)

elif menu == "🐮 Hayvan Kartları & Foto":
    st.title("🐮 Hayvan Kartları ve Fotoğraf Yönetimi")
    t1, t2 = st.tabs(["Yeni Hayvan / Güncelle", "Hayvan Kartı Görüntüle"])

    with t1:
        with st.form("h_form", clear_on_submit=True):
            c1, c2, c3 = st.columns(3)
            kupe = c1.text_input("Küpe No (Örn: TR4500012345)")
            irk = c2.selectbox("Irk", ["Holstein", "Simental", "Montofon", "Angus", "Şarole", "Limuzin", "Melez"])
            cins = c3.selectbox("Cinsiyet", ["Dişi", "Erkek"])
            c4, c5, c6 = st.columns(3)
            grup = c4.selectbox("Grup", ["Süt", "Besi", "Düve", "Buzağı", "Kuru Dönem"])
            padok = c5.text_input("Padok")
            dogum = c6.date_input("Doğum Tarihi", datetime.now())
            c7, c8, c9 = st.columns(3)
            anne = c7.text_input("Anne Küpe No")
            baba = c8.text_input("Baba Küpe No")
            lakt = c9.number_input("Laktasyon Sayısı", min_value=0, step=1)
            notlar = st.text_input("Özel Notlar")
            foto = st.file_uploader("Hayvan Fotoğrafı Çek veya Seç", type=["jpg", "jpeg", "png"])

            if st.form_submit_button("Hayvanı Kaydet"):
                if kupe:
                    f_str = resmi_kucult(foto)
                    with engine.begin() as conn:
                        conn.execute(text("""
                            INSERT INTO hayvanlar (kupe_no, irk, cinsiyet, grup, padok, dogum_tarihi, anne_kupe, baba_kupe, laktasyon, notlar, foto_base64, durum, ekleyen)
                            VALUES (:k, :i, :c, :g, :p, :d, :ak, :bk, :l, :n, :f, 'Aktif', :ek)
                            ON CONFLICT (kupe_no) DO UPDATE SET
                            irk=:i, cinsiyet=:c, grup=:g, padok=:p, dogum_tarihi=:d, anne_kupe=:ak, baba_kupe=:bk, laktasyon=:l, notlar=:n,
                            foto_base64=COALESCE(:f, hayvanlar.foto_base64)
                        """), {"k": kupe.upper().strip(), "i": irk, "c": cins, "g": grup, "p": padok, "d": dogum.strftime("%Y-%m-%d"), "ak": anne, "bk": baba, "l": lakt, "n": notlar, "f": f_str, "ek": st.session_state.aktif_kullanici})
                    st.success(f"{kupe.upper()} kaydedildi!")

    with t2:
        df_all = pd.read_sql("SELECT * FROM hayvanlar", engine)
        if not df_all.empty:
            secilen = st.selectbox("Küpe Seçin:", df_all["kupe_no"].tolist())
            kayit = df_all[df_all["kupe_no"] == secilen].iloc[0]
            col_img, col_info = st.columns(2)
            with col_img:
                if kayit["foto_base64"]:
                    st.image(base64.b64decode(kayit["foto_base64"]), caption=secilen, use_container_width=True)
                else:
                    st.info("Bu hayvan için fotoğraf yüklenmemiş.")
            with col_info:
                st.write(f"**Irk / Cinsiyet:** {kayit['irk']} / {kayit['cinsiyet']}")
                st.write(f"**Grup / Padok:** {kayit['grup']} / {kayit['padok']}")
                st.write(f"**Doğum Tarihi:** {kayit['dogum_tarihi']} | **Laktasyon:** {kayit['laktasyon']}")
                st.write(f"**Anne / Baba:** {kayit['anne_kupe']} / {kayit['baba_kupe']}")
                st.write(f"**Notlar:** {kayit['notlar']}")
            st.dataframe(df_all.drop(columns=["foto_base64"]), use_container_width=True)

elif menu == "🥛 Süt & Üreme":
    st.title("🥛 Süt Verimi ve Üreme Takibi")
    t1, t2 = st.tabs(["Günlük Süt Girişi", "Tohumlama & Gebelik"])
    h_list = pd.read_sql("SELECT kupe_no FROM hayvanlar WHERE grup IN ('Süt', 'Düve', 'Kuru Dönem')", engine)["kupe_no"].tolist()

    with t1:
        with st.form("s_form", clear_on_submit=True):
            c1, c2, c3, c4 = st.columns(4)
            sk = c1.selectbox("Küpe No", h_list) if h_list else c1.text_input("Küpe No")
            st_t = c2.date_input("Tarih", datetime.now())
            sab = c3.number_input("Sabah (Lt)", min_value=0.0, step=0.5)
            aks = c4.number_input("Akşam (Lt)", min_value=0.0, step=0.5)
            if st.form_submit_button("Sütü Kaydet"):
                with engine.begin() as conn:
                    conn.execute(text("INSERT INTO sut (kupe_no, tarih, sabah, aksam, toplam, ekleyen) VALUES (:k, :t, :s, :a, :top, :ek)"),
                                 {"k": sk, "t": st_t.strftime("%Y-%m-%d"), "s": sab, "a": aks, "top": sab + aks, "ek": st.session_state.aktif_kullanici})
                st.success(f"{sk}: {sab + aks} Lt kaydedildi.")
        st.dataframe(pd.read_sql("SELECT * FROM sut ORDER BY id DESC", engine), use_container_width=True)

    with t2:
        with st.form("u_form", clear_on_submit=True):
            c1, c2, c3, c4 = st.columns(4)
            uk = c1.selectbox("Hayvan", h_list) if h_list else c1.text_input("Küpe No")
            tt = c2.date_input("Tohumlama Tarihi", datetime.now())
            boga = c3.text_input("Boğa Kodu")
            dur = c4.selectbox("Durum", ["Beklemede", "Gebe", "Boş"])
            if st.form_submit_button("Tohumlama Kaydet"):
                k21 = (tt + timedelta(days=21)).strftime("%Y-%m-%d")
                kuru = (tt + timedelta(days=220)).strftime("%Y-%m-%d")
                dog = (tt + timedelta(days=280)).strftime("%Y-%m-%d")
                with engine.begin() as conn:
                    conn.execute(text("""
                        INSERT INTO ureme (kupe_no, tohumlama_tarihi, boga_kodu, gebelik_durumu, kontrol_21_gun, kuruya_cikis, tahmini_dogum, ekleyen)
                        VALUES (:k, :t, :b, :d, :k21, :ku, :do, :ek)
                    """), {"k": uk, "t": tt.strftime("%Y-%m-%d"), "b": boga, "d": dur, "k21": k21, "ku": kuru, "do": dog, "ek": st.session_state.aktif_kullanici})
                st.success(f"Kaydedildi! 21. Gün Kontrol: {k21} | Kuruya Çıkış: {kuru} | Doğum: {dog}")
        st.dataframe(pd.read_sql("SELECT * FROM ureme ORDER BY id DESC", engine), use_container_width=True)

elif menu == "⚖️ Besi Tartım & GCAA":
    st.title("⚖️ Besi Tartım ve Günlük Canlı Ağırlık Artışı (GCAA)")
    b_list = pd.read_sql("SELECT kupe_no FROM hayvanlar WHERE grup IN ('Besi', 'Buzağı')", engine)["kupe_no"].tolist()
    with st.form("b_form", clear_on_submit=True):
        c1, c2, c3 = st.columns(3)
        bk = c1.selectbox("Besi Hayvanı", b_list) if b_list else c1.text_input("Küpe No")
        bt = c2.date_input("Tartım Tarihi", datetime.now())
        kg = c3.number_input("Ağırlık (kg)", min_value=20.0, step=1.0)
        if st.form_submit_button("Tartımı Kaydet"):
            onc = pd.read_sql(text("SELECT tarih, agirlik FROM tartim WHERE kupe_no=:k ORDER BY tarih DESC LIMIT 1"), engine, params={"k": bk})
            gcaa = 0.0
            if not onc.empty:
                et = datetime.strptime(onc.iloc[0]["tarih"], "%Y-%m-%d").date()
                gun = (bt - et).days
                if gun > 0:
                    gcaa = round((kg - onc.iloc[0]["agirlik"]) / gun, 2)
            with engine.begin() as conn:
                conn.execute(text("INSERT INTO tartim (kupe_no, tarih, agirlik, gcaa, ekleyen) VALUES (:k, :t, :a, :g, :ek)"),
                             {"k": bk, "t": bt.strftime("%Y-%m-%d"), "a": kg, "g": gcaa, "ek": st.session_state.aktif_kullanici})
            st.success(f"{bk} kaydedildi ({kg} kg) | GCAA: {gcaa} kg/gün")
    st.dataframe(pd.read_sql("SELECT * FROM tartim ORDER BY id DESC", engine), use_container_width=True)

elif menu == "💉 Sağlık & Arınma Süresi":
    st.title("💉 Sağlık, Tedavi ve İlaç Arınma Süresi Takibi")
    tum = pd.read_sql("SELECT kupe_no FROM hayvanlar", engine)["kupe_no"].tolist()
    with st.form("sag_form", clear_on_submit=True):
        c1, c2 = st.columns(2)
        hk = c1.selectbox("Hayvan", tum) if tum else c1.text_input("Küpe No")
        isl = c2.selectbox("İşlem", ["Aşılama", "Mastitis Tedavisi", "Ayak Bakımı", "Parazit", "Antibiyotik / Genel Tedavi"])
        c3, c4, c5 = st.columns(3)
        ut = c3.date_input("Uygulama Tarihi", datetime.now())
        arinma_gun = c4.number_input("İlaç Arınma Süresi (Gün)", min_value=0, value=0)
        hat_gun = c5.number_input("Sonraki Kontrol/Aşı (Gün Sonra)", min_value=0, value=14)
        ilac = st.text_input("İlaç Adı ve Notlar")
        if st.form_submit_button("Kaydet"):
            ab = (ut + timedelta(days=int(arinma_gun))).strftime("%Y-%m-%d") if arinma_gun > 0 else ""
            ht = (ut + timedelta(days=int(hat_gun))).strftime("%Y-%m-%d") if hat_gun > 0 else ""
            with engine.begin() as conn:
                conn.execute(text("""
                    INSERT INTO saglik (kupe_no, tarih, islem_turu, ilac_adi, arinma_bitis, hatirlatma_tarihi, ekleyen)
                    VALUES (:k, :t, :i, :il, :ab, :ht, :ek)
                """), {"k": hk, "t": ut.strftime("%Y-%m-%d"), "i": isl, "il": ilac, "ab": ab, "ht": ht, "ek": st.session_state.aktif_kullanici})
            st.success("Sağlık kaydı eklendi!")
    st.dataframe(pd.read_sql("SELECT * FROM saglik ORDER BY id DESC", engine), use_container_width=True)

elif menu == "🌾 Yem Stok & Rasyon":
    st.title("🌾 Yem Depo Stok Takibi")
    with st.form("yem_form", clear_on_submit=True):
        c1, c2, c3, c4 = st.columns(4)
        y_ad = c1.selectbox("Yem Türü", ["Mısır Silajı", "Yonca Kuru Otu", "Buğday Samanı", "Süt Yemi", "Besi Yemi", "Arpa / Mısır", "Küspe"])
        y_isl = c2.selectbox("İşlem", ["Depoya Giriş (+)", "Tüketim / Çıkış (-)"])
        y_mik = c3.number_input("Miktar (kg)", min_value=1.0, step=50.0)
        y_fiy = c4.number_input("Birim Fiyat (TL/kg)", min_value=0.0, step=0.5)
        if st.form_submit_button("Stok İşlemini Kaydet"):
            net_mik = y_mik if "Giriş" in y_isl else -y_mik
            with engine.begin() as conn:
                conn.execute(text("INSERT INTO yem_stok (tarih, yem_adi, islem, miktar_kg, birim_fiyat, ekleyen) VALUES (:t, :y, :i, :m, :f, :ek)"),
                             {"t": datetime.now().strftime("%Y-%m-%d"), "y": y_ad, "i": y_isl, "m": net_mik, "f": y_fiy, "ek": st.session_state.aktif_kullanici})
            st.success("Stok güncellendi!")

    df_y = pd.read_sql("SELECT * FROM yem_stok", engine)
    if not df_y.empty:
        st.subheader("📦 Güncel Depo Stok Durumu (kg)")
        stok_ozet = df_y.groupby("yem_adi")["miktar_kg"].sum().reset_index()
        st.dataframe(stok_ozet, use_container_width=True)

elif menu == "💰 Gelir - Gider":
    st.title("💰 Çiftlik Gelir ve Gider Takibi")
    with st.form("f_form", clear_on_submit=True):
        c1, c2, c3, c4 = st.columns(4)
        ft = c1.date_input("Tarih", datetime.now())
        ftur = c2.selectbox("Tür", ["Gelir", "Gider"])
        fkat = c3.selectbox("Kategori", ["Süt Satışı", "Hayvan/Kesim Satışı", "Yem Alımı", "Veteriner & İlaç", "İşçilik & Elektrik", "Diğer"])
        ftut = c4.number_input("Tutar (TL)", min_value=0.0, step=100.0)
        fack = st.text_input("Açıklama")
        if st.form_submit_button("Kaydet"):
            with engine.begin() as conn:
                conn.execute(text("INSERT INTO finans (tarih, tur, kategori, tutar, aciklama, ekleyen) VALUES (:t, :tu, :k, :tut, :a, :ek)"),
                             {"t": ft.strftime("%Y-%m-%d"), "tu": ftur, "k": fkat, "tut": ftut, "a": fack, "ek": st.session_state.aktif_kullanici})
            st.success("Finans kaydı eklendi!")

    df_fin = pd.read_sql("SELECT * FROM finans ORDER BY id DESC", engine)
    if not df_fin.empty:
        gelir = df_fin[df_fin["tur"] == "Gelir"]["tutar"].sum()
        gider = df_fin[df_fin["tur"] == "Gider"]["tutar"].sum()
        m1, m2, m3 = st.columns(3)
        m1.metric("Toplam Gelir", f"{gelir:,.2f} TL")
        m2.metric("Toplam Gider", f"{gider:,.2f} TL")
        m3.metric("Net Durum", f"{(gelir - gider):,.2f} TL")
        st.dataframe(df_fin, use_container_width=True)

elif menu == "👥 Kullanıcılar & Excel":
    st.title("👥 Çoklu Kullanıcı Yönetimi ve Excel Raporu")
    if st.session_state.aktif_rol == "Yönetici":
        with st.form("u_add", clear_on_submit=True):
            c1, c2, c3 = st.columns(3)
            yk = c1.text_input("Yeni Kullanıcı Adı")
            ys = c2.text_input("Şifre")
            yr = c3.selectbox("Yetki", ["Personel", "Veteriner", "Yönetici"])
            if st.form_submit_button("Kullanıcı Ekle"):
                if yk and ys:
                    with engine.begin() as conn:
                        conn.execute(text("INSERT INTO kullanicilar (kullanici_adi, sifre, rol) VALUES (:k, :s, :r) ON CONFLICT (kullanici_adi) DO UPDATE SET sifre=:s, rol=:r"),
                                     {"k": yk.strip(), "s": ys.strip(), "r": yr})
                    st.success(f"{yk} kullanıcısı oluşturuldu!")

    st.subheader("📥 Tüm Verileri Excel İndir")
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        pd.read_sql("SELECT * FROM hayvanlar", engine).drop(columns=["foto_base64"], errors="ignore").to_excel(writer, sheet_name="Hayvanlar", index=False)
        pd.read_sql("SELECT * FROM sut", engine).to_excel(writer, sheet_name="Sut", index=False)
        pd.read_sql("SELECT * FROM ureme", engine).to_excel(writer, sheet_name="Ureme", index=False)
        pd.read_sql("SELECT * FROM tartim", engine).to_excel(writer, sheet_name="Tartim", index=False)
        pd.read_sql("SELECT * FROM saglik", engine).to_excel(writer, sheet_name="Saglik", index=False)
        pd.read_sql("SELECT * FROM yem_stok", engine).to_excel(writer, sheet_name="Yem_Stok", index=False)
        pd.read_sql("SELECT * FROM finans", engine).to_excel(writer, sheet_name="Finans", index=False)

    st.download_button("📊 Excel Raporunu İndir (.xlsx)", data=output.getvalue(), file_name=f"ayildiz_suru_{datetime.now().strftime('%Y_%m_%d')}.xlsx")
