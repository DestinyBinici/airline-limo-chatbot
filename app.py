import streamlit as st
import re
import pdfplumber
from datetime import datetime

st.set_page_config(
    page_title="Airline Limo Dispatcher Chatbot",
    layout="wide"
)

st.markdown(
    """
    <style>
    .stApp {
        background-image:
            linear-gradient(rgba(0,0,0,0.45), rgba(0,0,0,0.45)),
            url("https://png.pngtree.com/background/20230614/original/pngtree-black-limousine-parked-at-front-of-building-picture-image_3516319.jpg");
        background-size: cover;
        background-position: center;
        background-attachment: fixed;
    }

    .block-container {
        max-width: 1050px;
        padding-top: 40px;
        padding-bottom: 40px;
    }

    h1, h2, h3, h4, p, label {
        color: white !important;
        text-shadow: 1px 1px 4px rgba(0,0,0,0.8);
    }

    .main-title {
        text-align: center;
        color: white;
        font-size: 52px;
        font-weight: 800;
        margin-bottom: 8px;
        text-shadow: 2px 2px 8px rgba(0,0,0,0.9);
    }

    .subtitle {
        text-align: center;
        color: #f3f4f6;
        font-size: 18px;
        margin-bottom: 35px;
        text-shadow: 1px 1px 5px rgba(0,0,0,0.9);
    }

    .stTextArea textarea {
        background-color: rgba(255,255,255,0.94) !important;
        color: black !important;
        border-radius: 14px !important;
        border: none !important;
        font-size: 15px !important;
    }

    .stFileUploader {
        background: rgba(255,255,255,0.10);
        padding: 16px;
        border-radius: 16px;
        backdrop-filter: blur(4px);
    }

    .stButton button {
        width: 100%;
        background: linear-gradient(90deg, #111827, #374151);
        color: white;
        border-radius: 14px;
        border: none;
        padding: 15px;
        font-size: 18px;
        font-weight: 700;
    }

    .stButton button:hover {
        background: linear-gradient(90deg, #374151, #111827);
        color: white;
    }

    div[data-testid="stAlert"] {
        border-radius: 16px;
    }
    </style>
    """,
    unsafe_allow_html=True
)

st.markdown(
    """
    <div class="main-title">Airline Limo Dispatcher Chatbot</div>
    <div class="subtitle">
        Mail, PDF ve LimoAnywhere grid satırlarını analiz eden dispatcher assistant.
    </div>
    """,
    unsafe_allow_html=True
)

uploaded_file = st.file_uploader("PDF rezervasyon dosyası yükle:", type=["pdf"])

mail_text = st.text_area("Veya rezervasyon mailini buraya yapıştır:", height=300)

grid_text = st.text_area(
    "LimoAnywhere / Dispatch Grid satırlarını buraya yapıştır:",
    height=250
)


def read_pdf(file):
    text = ""
    with pdfplumber.open(file) as pdf:
        for page in pdf.pages:
            page_text = page.extract_text()
            if page_text:
                text += page_text + "\n"
    return text


def get_text():
    if uploaded_file is not None:
        return read_pdf(uploaded_file)
    return mail_text


def find_airline(text):
    t = text.lower()
    if "delta" in t or re.search(r"\bdl\s?\d+", t):
        return "Delta"
    if "american" in t or "aaopssupport" in t or re.search(r"\baa\s?\d+", t):
        return "American"
    return "Bilinmiyor"


def find_flights(text):
    flights = re.findall(r"\b(AA\s?\d{2,5}|DL\s?\d{2,5})\b", text, re.IGNORECASE)
    return list(dict.fromkeys([f.replace(" ", "").upper() for f in flights]))


def find_times(text):
    full_date_pattern = r"\d{1,2}\s+[A-Za-z]{3,9}\s+\d{4}\s+\d{1,2}:\d{2}"
    full_dates = re.findall(full_date_pattern, text)
    am_pm_times = re.findall(r"\d{1,2}:\d{2}\s?(?:AM|PM|am|pm)", text)
    return full_dates + am_pm_times


def find_passenger(text):
    passengers = re.findall(r"\b(?:FO|CA|FA)\s+[A-Za-z]+\s+[A-Za-z]+", text)
    passengers = list(dict.fromkeys(passengers))
    return ", ".join(passengers) if passengers else "Bulunamadı"


def find_hotels(text):
    hotels = []
    keywords = ["hotel", "marriott", "hilton", "palmer", "drake"]

    for line in text.splitlines():
        line_clean = line.strip()

        if any(word in line_clean.lower() for word in keywords):
            if "flight" not in line_clean.lower():
                line_clean = line_clean.replace("Drop Location", "")
                line_clean = line_clean.replace("Pick Up Location", "")
                line_clean = line_clean.replace("UNCHANGED", "")
                line_clean = line_clean.strip()
                hotels.append(line_clean)

    return list(dict.fromkeys(hotels))


def is_revision(text):
    t = text.lower()
    return (
        "original reservation revised to" in t
        or "revised to" in t
        or "unchanged" in t
    )


def is_cancel(text):
    t = text.lower()
    return (
        "cancel transportation" in t
        or "cancel reservation" in t
        or "cancelled" in t
    )


def find_job_type(text):
    t = text.lower()

    if is_revision(text):
        return "Revision / Change"

    if is_cancel(text):
        return "Cancel"

    if "pick up-1" in t and "pick up-2" in t:
        return "Arrival + Departure"

    if "arrival flight" in t:
        return "Arrival"

    if "departure flight" in t:
        return "Departure"

    return "Bilinmiyor"


def pickup_location(airline, text):
    t = text.lower()

    if airline == "American":
        return "3E lower level middle lane and second curb"

    if airline == "Delta":
        if "mdw" in t:
            return "Door 2"
        if "ord" in t:
            return "5D lower level first curb"

    return "Bulunamadı"


def normalize_hotel(name):
    name = name.lower()
    name = name.replace("ord -", "")
    name = name.replace("mdw -", "")
    name = name.replace("unchanged", "")
    name = name.replace("hotel", "")
    return name.strip()


def parse_time_for_compare(time_text):
    try:
        if "AM" in time_text.upper() or "PM" in time_text.upper():
            return datetime.strptime(time_text.upper().replace(" ", ""), "%I:%M%p")
        return datetime.strptime(time_text, "%d %B %Y %H:%M")
    except:
        return None


def parse_grid_rows(grid_text):
    rows = []

    for line in grid_text.splitlines():
        line = line.strip()
        if not line:
            continue

        airline = find_airline(line)
        flights = find_flights(line)
        times = find_times(line)
        hotels = find_hotels(line)

        conf_match = re.search(r"\b\d{5,6}\b", line)
        conf = conf_match.group(0) if conf_match else "Bulunamadı"

        driver = "Bulunamadı"
        possible_drivers = ["MAHSUN", "ADNAN", "BAYRAM", "MURAD", "AREE", "ERSAL", "ADAR"]

        for d in possible_drivers:
            if d.lower() in line.lower():
                driver = d.title()

        rows.append({
            "conf": conf,
            "driver": driver,
            "airline": airline,
            "flights": flights,
            "times": times,
            "hotels": hotels
        })

    return rows


def compare_with_grid(new_airline, new_hotels, new_times, grid_rows):
    suggestions = []

    if not grid_rows:
        return "Grid bilgisi yok.", suggestions

    if not new_hotels or not new_times:
        return "Saat veya hotel eksik.", suggestions

    new_hotel = normalize_hotel(new_hotels[0])
    new_time = parse_time_for_compare(new_times[0])

    for row in grid_rows:
        if row["airline"] != new_airline:
            continue

        if not row["hotels"] or not row["times"]:
            continue

        grid_hotel = normalize_hotel(row["hotels"][0])
        grid_time = parse_time_for_compare(row["times"][0])

        same_hotel = new_hotel in grid_hotel or grid_hotel in new_hotel

        if new_time and grid_time:
            diff = abs((new_time - grid_time).total_seconds()) / 60
        else:
            diff = None

        if same_hotel and diff is not None and diff <= 10:
            suggestions.append({
                "conf": row["conf"],
                "driver": row["driver"],
                "time": row["times"][0],
                "hotel": row["hotels"][0],
                "reason": f"Saat farkı {int(diff)} dakika."
            })

    if suggestions:
        return "✅ Merge yapılabilir.", suggestions

    return "❌ Uygun merge işi bulunamadı.", suggestions


def driver_message(airline, flights, hotels, times, passenger, pickup, job_type):
    flight_text = ", ".join(flights) if flights else "N/A"
    hotel_text = ", ".join(hotels) if hotels else "N/A"
    time_text = ", ".join(times) if times else "N/A"

    if job_type == "Revision / Change":
        return f"""
Hello,

Please update this existing {airline} reservation.

This is a REVISION / CHANGE notice.

Passenger: {passenger}
Flight: {flight_text}
Hotel: {hotel_text}
Updated Pickup Time: {time_text}
Pickup Location: {pickup}

Please confirm the updated information.

Thank you.
"""

    if job_type == "Cancel":
        return f"""
Hello,

Please cancel this {airline} reservation.

Passenger: {passenger}
Flight: {flight_text}
Hotel: {hotel_text}

Thank you.
"""

    return f"""
Hello,

Please handle this {airline} crew transfer.

Passenger: {passenger}
Flight: {flight_text}
Hotel: {hotel_text}
Pickup Time: {time_text}
Pickup Location: {pickup}

Please confirm the crew information before pickup.

Thank you.
"""


if st.button("Rezervasyonu Analiz Et"):
    text = get_text()

    if not text.strip():
        st.error("Lütfen mail yapıştır veya PDF yükle.")

    else:
        airline = find_airline(text)
        flights = find_flights(text)
        times = find_times(text)
        passenger = find_passenger(text)
        hotels = find_hotels(text)
        job_type = find_job_type(text)
        pickup = pickup_location(airline, text)

        grid_rows = parse_grid_rows(grid_text)
        merge_result, merge_suggestions = compare_with_grid(
            airline,
            hotels,
            times,
            grid_rows
        )

        st.subheader("📌 Rezervasyon Analizi")

        st.write("### Havayolu")
        st.success(airline)

        st.write("### İş Tipi")
        st.success(job_type)

        if is_revision(text):
            st.error("⚠️ Bu REVISION / CHANGE maili. Sistemdeki mevcut rezervasyonu güncelle.")

        if is_cancel(text):
            st.error("⚠️ Bu CANCEL maili olabilir. Sisteme yeni iş olarak girme.")

        st.write("### Flight Number")
        st.info(", ".join(flights) if flights else "Bulunamadı")

        st.write("### Hotel")
        st.info(", ".join(hotels) if hotels else "Bulunamadı")

        st.write("### Pickup Time")
        st.info(", ".join(times) if times else "Bulunamadı")

        st.write("### Passenger Name")
        st.info(passenger)

        st.write("### Pickup Location")
        st.info(pickup)

        st.write("### 🔎 Grid / Merge Kontrolü")
        st.warning(merge_result)

        if merge_suggestions:
            st.write("### ✅ Merge Önerileri")

            for item in merge_suggestions:
                st.success(
                    f"Conf#: {item['conf']} | Driver: {item['driver']} | Time: {item['time']} | Hotel: {item['hotel']} | {item['reason']}"
                )

        st.write("### 🚗 Şoföre İngilizce Mesaj")
        st.text_area(
            "Kopyalanabilir mesaj:",
            driver_message(
                airline,
                flights,
                hotels,
                times,
                passenger,
                pickup,
                job_type
            ),
            height=250
        )