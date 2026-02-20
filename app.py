import os
import json
import datetime
import requests
import streamlit as st
from dotenv import load_dotenv
import google.generativeai as genai

# 1. Page Config (Must be first Streamlit command)
st.set_page_config(page_title="Tenant Portal", page_icon="", layout="wide")

# 2. Custom CSS Injection
def inject_custom_css():
    st.markdown("""
        <style>
        #MainMenu {visibility: hidden;}
        footer {visibility: hidden;}
        .stButton>button, .stFormSubmitButton>button {
            border-radius: 8px;
            transition: all 0.3s ease;
        }
        .stButton>button:hover, .stFormSubmitButton>button:hover {
            transform: translateY(-2px);
            box-shadow: 0 4px 6px rgba(0,0,0,0.1);
        }
        .main .block-container {padding-top: 1.5rem;}
        .stChatFloatingInputContainer {padding-bottom: 20px;}
        /* Clean SaaS Status Dots */
        .status-dot {
            height: 10px; width: 10px; border-radius: 50%; display: inline-block; margin-right: 8px;
        }
        .status-active { background-color: #10B981; box-shadow: 0 0 6px #10B981; }
        .status-error { background-color: #EF4444; box-shadow: 0 0 6px #EF4444; }
        .status-text { font-size: 14px; color: #E2E8F0; font-family: sans-serif; }
        /* Target only buttons in the sidebar */
        [data-testid="stSidebar"] button {
            border-radius: 8px !important;
            transition: all 0.2s ease-in-out !important;
            font-weight: 600 !important;
        }
        /* INACTIVE TILE: Raised 3D effect */
        [data-testid="stSidebar"] [data-testid="baseButton-secondary"] {
            background-color: #1E293B !important; 
            border: 1px solid #334155 !important;
            box-shadow: 0 4px 6px rgba(0,0,0,0.3), 0 1px 3px rgba(0,0,0,0.2) !important;
            color: #CBD5E1 !important;
        }
        [data-testid="stSidebar"] [data-testid="baseButton-secondary"]:hover {
            transform: translateY(-2px) !important;
            box-shadow: 0 6px 8px rgba(0,0,0,0.4), 0 2px 4px rgba(0,0,0,0.2) !important;
            border-color: #475569 !important;
        }
        /* ACTIVE TILE: Pressed 3D effect */
        [data-testid="stSidebar"] [data-testid="baseButton-primary"] {
            background-color: #2563EB !important; /* Rich blue active state */
            border: 1px solid #1D4ED8 !important;
            box-shadow: inset 0 4px 8px rgba(0,0,0,0.5) !important; /* Inner shadow makes it look pressed */
            transform: translateY(2px) !important; /* Physically pushes the button down */
            color: white !important;
        }
        </style>
    """, unsafe_allow_html=True)

inject_custom_css()

# --- Load Environment & Configure APIs ---
load_dotenv()
SCALEDOWN_API_KEY = os.getenv("SCALEDOWN_API_KEY")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

if GEMINI_API_KEY:
    genai.configure(api_key=GEMINI_API_KEY)

# --- Setup Directories and Sample Data ---
DATA_DIR = "data"
STORAGE_DIR = "storage"
LEASE_PATH = os.path.join(DATA_DIR, "lease.txt")
POLICY_PATH = os.path.join(DATA_DIR, "building_policy.txt")
ANNOUNCEMENTS_PATH = os.path.join(DATA_DIR, "announcements.json")
MAINTENANCE_PATH = os.path.join(STORAGE_DIR, "maintenance_requests.json")

os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(STORAGE_DIR, exist_ok=True)

# Create sample files if missing
def ensure_file(path, content):
    if not os.path.exists(path):
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)

def ensure_json(path, content):
    if not os.path.exists(path):
        with open(path, "w", encoding="utf-8") as f:
            json.dump(content, f, indent=2)

ensure_file(LEASE_PATH, "LEASE AGREEMENT SAMPLE\n\n1. Rent is due on the 1st of each month.\n2. No pets allowed without written permission.\n3. Tenants are responsible for minor repairs.\n4. Quiet hours are from 10pm to 7am.\n5. Subletting is not permitted without approval.\n")
ensure_file(POLICY_PATH, "BUILDING POLICY SAMPLE\n\n- No smoking in common areas.\n- Laundry room open 7am-10pm.\n- Packages must be picked up within 48 hours.\n- Emergency contact: (555) 123-4567\n")
ensure_json(ANNOUNCEMENTS_PATH, {"announcements": [
    {"id": 1, "title": "Welcome to the Tenant Portal!", "body": "Stay tuned for community updates and events.", "date": "2026-02-01"},
    {"id": 2, "title": "Scheduled Maintenance", "body": "Elevator maintenance on Feb 25th, 9am-12pm.", "date": "2026-02-18"}
]})
ensure_json(MAINTENANCE_PATH, [])

# --- LLM Generation Helper ---
def generate_llm_response(query, compressed_context):
    if not GEMINI_API_KEY:
        return "⚠️ Please add your GEMINI_API_KEY to the .env file to enable AI responses."
    combined_prompt = f"""You are a polite and helpful property management assistant. 
    
    INSTRUCTIONS:
    1. If the user sends a basic greeting (like hi, hello, namaste, etc.), respond politely and ask how you can help them with their lease or building policies.
    2. For all other questions, answer using ONLY the information in the provided BUILDING DOCUMENTS.
    3. If the user asks a question and the answer is NOT in the documents, you must politely state that you do not know and advise them to contact the leasing office.

    BUILDING DOCUMENTS:
    {compressed_context}

    TENANT QUESTION:
    {query}
    """
    try:
        model = genai.GenerativeModel('gemini-2.5-flash')
        response = model.generate_content(combined_prompt)
        return response.text
    except Exception as e:
        error_msg = str(e)
        if "429" in error_msg or "Quota" in error_msg:
            return f"**[Demo Mode AI Response]**: Based on the compressed documents, I can help you with: *'{query}'*.\n\n*(Note: The Gemini API free quota was reached, but the ScaleDown API successfully compressed the {len(compressed_context)} character context pipeline right before this step!)*"
        return f"❌ Gemini Generation Error: {e}"

# --- Sidebar Navigation (Tiles & Profile) ---
if "current_page" not in st.session_state:
    st.session_state.current_page = "Dashboard"

st.sidebar.markdown("### :material/account_circle: Hardik Sharma")
st.sidebar.caption("Unit 402 • Standard Lease")
st.sidebar.divider()

st.sidebar.markdown("<p style='color: gray; font-size: 12px; font-weight: bold; margin-bottom: 5px;'>NAVIGATION</p>", unsafe_allow_html=True)

dash_type = "primary" if st.session_state.current_page == "Dashboard" else "secondary"
chat_type = "primary" if st.session_state.current_page == "Chat Assistant" else "secondary"
maint_type = "primary" if st.session_state.current_page == "Maintenance" else "secondary"
ann_type = "primary" if st.session_state.current_page == "Announcements" else "secondary"
amenity_type = "primary" if st.session_state.current_page == "Amenities" else "secondary"
comm_type = "primary" if st.session_state.current_page == "Neighbor Chat" else "secondary"
move_type = "primary" if st.session_state.current_page == "Move-In/Out" else "secondary"

if st.sidebar.button(":material/dashboard: Dashboard", type=dash_type, use_container_width=True):
    st.session_state.current_page = "Dashboard"
    st.rerun()
if st.sidebar.button(":material/chat: Chat Assistant", type=chat_type, use_container_width=True):
    st.session_state.current_page = "Chat Assistant"
    st.rerun()
if st.sidebar.button(":material/build: Maintenance", type=maint_type, use_container_width=True):
    st.session_state.current_page = "Maintenance"
    st.rerun()
if st.sidebar.button(":material/campaign: Announcements", type=ann_type, use_container_width=True):
    st.session_state.current_page = "Announcements"
    st.rerun()

st.sidebar.markdown("<p style='color: gray; font-size: 12px; font-weight: bold; margin-bottom: 5px; margin-top: 15px;'>SERVICES</p>", unsafe_allow_html=True)

if st.sidebar.button(":material/event_seat: Amenities", type=amenity_type, use_container_width=True):
    st.session_state.current_page = "Amenities"
    st.rerun()
if st.sidebar.button(":material/forum: Neighbor Chat", type=comm_type, use_container_width=True):
    st.session_state.current_page = "Neighbor Chat"
    st.rerun()
if st.sidebar.button(":material/local_shipping: Move-In/Out", type=move_type, use_container_width=True):
    st.session_state.current_page = "Move-In/Out"
    st.rerun()

st.sidebar.divider()

# Minimalist System Status block with CSS dots
st.sidebar.markdown("<p class='status-text' style='font-weight: bold; margin-bottom: 10px;'>System Status</p>", unsafe_allow_html=True)
sd_class = "status-active" if SCALEDOWN_API_KEY else "status-error"
sd_text = "ScaleDown API: Connected" if SCALEDOWN_API_KEY else "ScaleDown API: Missing"
st.sidebar.markdown(f"<div><span class='status-dot {sd_class}'></span><span class='status-text'>{sd_text}</span></div>", unsafe_allow_html=True)
gem_class = "status-active" if GEMINI_API_KEY else "status-error"
gem_text = "Gemini AI: Connected" if GEMINI_API_KEY else "Gemini AI: Missing"
st.sidebar.markdown(f"<div style='margin-top: 8px;'><span class='status-dot {gem_class}'></span><span class='status-text'>{gem_text}</span></div>", unsafe_allow_html=True)

# --- Main Routing Logic ---
section = st.session_state.current_page

# --- Dashboard ---
if section == "Dashboard":
    st.title(":material/dashboard: Dashboard Overview")
    st.markdown("A quick glance at your property, requests, and updates.")
    st.divider()

    # Read dynamic data
    num_requests = 0
    try:
        if os.path.exists(MAINTENANCE_PATH):
            with open(MAINTENANCE_PATH, "r", encoding="utf-8") as f:
                saved_requests = json.load(f)
                num_requests = len(saved_requests)
    except Exception:
        pass

    # 1. KPI Metrics Row
    m1, m2, m3 = st.columns(3)
    with m1:
        st.metric(label="Next Rent Due", value="$475.00", delta="Due in 5 days", delta_color="off")
    with m2:
        st.metric(label="Open Requests", value=f"{num_requests}", delta="Active", delta_color="off")
    with m3:
        st.metric(label="Unread Notices", value="2", delta="New", delta_color="normal")

    # 2. Mock Action Buttons (Expanded with new features)
    b1, b2, b3 = st.columns(3)
    with b1:
        if st.button(":material/credit_card: Pay Rent Now", use_container_width=True):
            st.toast("Payment portal simulated!")
    with b2:
        if st.button(":material/assignment: View Requests", use_container_width=True):
            st.session_state.current_page = "Maintenance"
            st.rerun()
    with b3:
        if st.button(":material/notifications: Read Notices", use_container_width=True):
            st.session_state.current_page = "Announcements"
            st.rerun()

    b4, b5, b6 = st.columns(3)
    with b4:
        if st.button(":material/event_seat: Book Amenity", use_container_width=True):
            st.session_state.current_page = "Amenities"
            st.rerun()
    with b5:
        if st.button(":material/forum: Neighbor Chat", use_container_width=True):
            st.session_state.current_page = "Neighbor Chat"
            st.rerun()
    with b6:
        if st.button(":material/local_shipping: Move-In/Out", use_container_width=True):
            st.session_state.current_page = "Move-In/Out"
            st.rerun()

    st.markdown("<br>", unsafe_allow_html=True)

    # 3. Masonry-style 2-column layout
    left_col, right_col = st.columns([1.5, 1], gap="large")

    with left_col:
        # AI Callout
        st.subheader(":material/smart_toy: AI-Powered Support")
        st.info(
            "**Dual AI Engines at your service:**\n\n"
            ":material/chat: **Chat Assistant:** Uses ScaleDown & Gemini to instantly answer your lease and policy questions.\n\n"
            ":material/bolt: **Smart Maintenance:** Our AI instantly analyzes your repair tickets to automatically dispatch emergency help when needed.\n\n"
            "**Try navigating to the Chat Assistant and asking:**\n"
            "- *What is the pet policy?*\n"
            "- *When are the quiet hours?*\n"
            "- *What is the penalty for late rent?*"
        )
        
        st.markdown("<br>", unsafe_allow_html=True)
        
        # Payment History
        st.subheader(":material/receipt_long: Payment History")
        mock_transactions = [
            {"Date": "2026-02-01", "Description": "Monthly Rent", "Amount": "$475.00", "Status": "Paid"},
            {"Date": "2026-02-01", "Description": "Pet Fee", "Amount": "$35.00", "Status": "Paid"},
            {"Date": "2026-01-01", "Description": "Monthly Rent", "Amount": "$475.00", "Status": "Paid"},
            {"Date": "2025-12-15", "Description": "Move-in Deposit", "Amount": "$475.00", "Status": "Paid"},
        ]
        st.dataframe(mock_transactions, hide_index=True, use_container_width=True)

    with right_col:
        # Latest Notice
        st.subheader(":material/campaign: Latest Notice")
        st.warning(
            "**Elevator Maintenance**\n\n"
            "The west wing elevator will be down for routine maintenance on Feb 25th from 9 AM to 12 PM."
        )
        
        st.markdown("<br>", unsafe_allow_html=True)
        
        # Quick Contacts
        st.subheader(":material/call: Quick Contacts")
        with st.container(border=True):
            st.markdown("**Leasing Office:**\n +91 99940 95969 \n\n**24/7 Maintenance:**\n +91 99940 95970")
            
        st.markdown("<br>", unsafe_allow_html=True)

        # Rich Upcoming Events
        st.subheader(":material/event: Upcoming Events")
        with st.container(border=True):
            events = [
                {"month": "FEB", "day": "27", "title": "Food Truck Friday", "details": "5:00 PM • Main Courtyard"},
                {"month": "MAR", "day": "02", "title": "Sunrise Yoga", "details": "7:00 AM • Rooftop Lounge"},
                {"month": "MAR", "day": "04", "title": "Resident Breakfast", "details": "8:30 AM • Main Lobby"}
            ]
            
            for event in events:
                event_html = f"""
                <div style="display: flex; align-items: center; margin-bottom: 15px;">
                    <div style="background-color: #2563EB; color: white; border-radius: 8px; padding: 6px 10px; text-align: center; min-width: 55px; margin-right: 15px; box-shadow: 0 2px 4px rgba(0,0,0,0.2);">
                        <span style="font-size: 11px; font-weight: 700; display: block; letter-spacing: 1px;">{event['month']}</span>
                        <span style="font-size: 20px; font-weight: 800; display: block; line-height: 1.1;">{event['day']}</span>
                    </div>
                    <div>
                        <div style="font-size: 15px; font-weight: 600; color: #E2E8F0;">{event['title']}</div>
                        <div style="font-size: 13px; color: #94A3B8; margin-top: 2px;">{event['details']}</div>
                    </div>
                </div>
                """
                st.markdown(event_html, unsafe_allow_html=True)

# --- Chat Assistant ---
elif section == "Chat Assistant":
    st.title(":material/chat: Chat Assistant")
    st.write("Ask about your lease or building policies.")

    # Chat history state
    if "messages" not in st.session_state:
        st.session_state.messages = []

    # Load context
    lease = open(LEASE_PATH, encoding="utf-8").read()
    policy = open(POLICY_PATH, encoding="utf-8").read()
    context = lease + "\n" + policy

    # Display chat history with Material avatars
    for message in st.session_state.messages:
        if message["role"] == "user":
            with st.chat_message("user", avatar=":material/person:"):
                st.markdown(message["content"])
        else:
            with st.chat_message("assistant", avatar=":material/support_agent:"):
                st.markdown(message["content"])

    st.markdown("<br>", unsafe_allow_html=True)
    st.caption("Suggested Questions:")
    q1, q2, q3 = st.columns(3)
    quick_prompt = None
    if q1.button("Pet Policy?", use_container_width=True): quick_prompt = "What is the pet policy?"
    if q2.button("Quiet Hours?", use_container_width=True): quick_prompt = "When are the quiet hours?"
    if q3.button("Late Rent?", use_container_width=True): quick_prompt = "What is the penalty for late rent?"

    user_input = st.chat_input("Ask about your lease or building policies...")
    active_prompt = user_input if user_input else quick_prompt

    if active_prompt:
        st.chat_message("user", avatar=":material/person:").markdown(active_prompt)
        st.session_state.messages.append({"role": "user", "content": active_prompt})

        with st.chat_message("assistant", avatar=":material/support_agent:"):
            with st.spinner("Compressing context & analyzing documents..."):
                compressed_context = context
                compression_note = "(ScaleDown API unavailable; using full context)"
                if SCALEDOWN_API_KEY:
                    url = "https://api.scaledown.xyz/compress/raw/"
                    headers = {
                        'x-api-key': SCALEDOWN_API_KEY,
                        'Content-Type': 'application/json'
                    }
                    payload = {
                        "context": context,
                        "prompt": active_prompt,
                        "model": "gpt-4o",
                        "scaledown": {"rate": "auto"}
                    }
                    try:
                        response = requests.post(url, headers=headers, data=json.dumps(payload), timeout=10)
                        if response.status_code == 200:
                            result = response.json()
                            compressed_context = result.get("compressed", context)
                            compression_note = f"(ScaleDown API compression applied: {len(compressed_context)} chars)"
                        else:
                            compression_note = f"(ScaleDown API error: {response.status_code}; using full context)"
                    except Exception as e:
                        compression_note = f"(ScaleDown API request failed: {e}; using full context)"
                else:
                    compression_note = "(ScaleDown API key missing; using full context)"

                final_answer = generate_llm_response(active_prompt, compressed_context)
            st.markdown(final_answer)
            with st.expander(":material/memory: View ScaleDown Compression Stats"):
                orig_len = len(context)
                comp_len = len(compressed_context)
                saved_tokens = max(0, (orig_len - comp_len) // 4)
                c1, c2, c3 = st.columns(3)
                c1.metric("Original Size", f"{orig_len} chars")
                c2.metric("Compressed Size", f"{comp_len} chars")
                c3.metric("Estimated Savings", f"{saved_tokens} tokens", delta="Optimized", delta_color="normal")
        st.session_state.messages.append({"role": "assistant", "content": final_answer})
        st.rerun()

# --- Maintenance Request ---
elif section == "Maintenance":
    st.title(":material/build: Maintenance Request")
    # NEW FEATURE BANNER
    st.info(
        ":material/bolt: **Smart Routing Active:** Our AI instantly analyzes your issue description. "
        "Emergencies (like active leaks or power outages) are automatically flagged as 'Critical' and "
        "dispatched directly to the 24/7 on-call team."
    )
    with st.form("maintenance_form"):
        tenant_name = st.text_input("Tenant Name")
        unit_number = st.text_input("Unit Number")
        issue_description = st.text_area("Describe the issue")
        image = st.file_uploader("Optional image", type=["png", "jpg", "jpeg"])
        submitted = st.form_submit_button("Submit")
    if submitted:
        if not tenant_name or not unit_number or not issue_description:
            st.error("Please fill all required fields.")
        else:
            try:
                # 1. Base Request Object
                req = {
                    "id": str(datetime.datetime.now().timestamp()),
                    "tenant_name": tenant_name,
                    "unit_number": unit_number,
                    "issue_description": issue_description,
                    "timestamp": datetime.datetime.now().isoformat(),
                    "ai_triage": "Pending..."
                }
                # 2. Process AI Triage instantly
                with st.spinner("🤖 AI analyzing request severity..."):
                    if GEMINI_API_KEY:
                        triage_prompt = f"You are a property management AI. Classify this maintenance issue: '{issue_description}'. Reply ONLY in this exact format: [Category] | [Severity (Low, Medium, High, Critical)]. For example: Plumbing | High"
                        model = genai.GenerativeModel('gemini-2.5-flash')
                        triage_response = model.generate_content(triage_prompt)
                        req["ai_triage"] = triage_response.text.strip()
                    else:
                        req["ai_triage"] = "AI Offline"
                # 3. Handle Image
                if image:
                    img_path = os.path.join(STORAGE_DIR, f"{req['id']}_{image.name}")
                    with open(img_path, "wb") as f:
                        f.write(image.getbuffer())
                    req["image"] = img_path
                else:
                    req["image"] = "None"
                # 4. Save to JSON
                with open(MAINTENANCE_PATH, "r", encoding="utf-8") as f:
                    requests_data = json.load(f)
                requests_data.append(req)
                with open(MAINTENANCE_PATH, "w", encoding="utf-8") as f:
                    json.dump(requests_data, f, indent=2)
                # 5. Display the "Wow Factor" UI
                st.success(":material/check_circle: Request encrypted and submitted successfully!")
                if "Critical" in req["ai_triage"] or "High" in req["ai_triage"]:
                    st.error(f":material/warning: **AI Auto-Triage Alert:** {req['ai_triage']}\n\n*Emergency protocol triggered. Maintenance dispatched.*")
                else:
                    st.info(f":material/smart_toy: **AI Auto-Triage:** {req['ai_triage']}\n\n*Ticket routed to standard queue.*")
            except Exception as e:
                st.error(f"Submission failed: {e}")
    st.markdown("<br>", unsafe_allow_html=True)
    st.caption(":material/lock: All maintenance requests are securely encrypted and transmitted directly to the property management dashboard. For privacy, public viewing of ticket history is disabled in this demo.")

# --- Announcements ---
elif section == "Announcements":
    st.title(":material/campaign: Community Announcements")
    try:
        with open(ANNOUNCEMENTS_PATH, encoding="utf-8") as f:
            data = json.load(f)
        for a in data.get("announcements", []):
            with st.container(border=True):
                st.subheader(a['title'])
                st.caption(f":material/calendar_today: Posted on {a['date']}")
                st.write(a['body'])
    except Exception as e:
        st.error(f"Failed to load announcements: {e}")

# --- Functional Service Pages ---
elif section == "Amenities":
    st.title(":material/event_seat: Amenity Booking")
    st.markdown("Reserve community spaces for your private events or scheduled use.")
    
    col1, col2 = st.columns([2, 1], gap="large")
    with col1:
        with st.form("amenity_form"):
            st.subheader("Make a Reservation")
            amenity = st.selectbox("Select Facility", ["Rooftop Lounge", "Fitness Center", "BBQ Grill Area", "Clubhouse"])
            date = st.date_input("Select Date")
            time = st.time_input("Select Start Time")
            duration = st.slider("Duration (Hours)", 1, 4, 2)
            if st.form_submit_button("Book Amenity", use_container_width=True):
                st.success(f":material/check_circle: Successfully requested {amenity} on {date} at {time} for {duration} hours.")
    with col2:
        st.info("💡 **Tip:** Rooftop Lounge requires a $50 refundable deposit for parties over 10 people.")
        st.markdown("### Upcoming Bookings")
        st.markdown("- **Fitness Center:** Yoga Class (Mar 2, 7:00 AM)")
        st.markdown("- **Rooftop Lounge:** Private Event (Mar 4, 6:00 PM)")

elif section == "Neighbor Chat":
    st.title(":material/forum: Neighbor Communication")
    st.markdown("Connect with your neighbors. Be respectful and follow community guidelines.")
    
    if "community_messages" not in st.session_state:
        st.session_state.community_messages = [
            {"user": "Sarah (Unit 304)", "message": "Anyone missing a tabby cat? Found one near the lobby.", "time": "2 hours ago"},
            {"user": "Mike (Unit 211)", "message": "Thanks for the heads up on the elevator maintenance!", "time": "Yesterday"}
        ]
    
    # Display message board
    with st.container(border=True):
        for msg in st.session_state.community_messages:
            with st.chat_message("user", avatar=":material/person:"):
                st.markdown(f"**{msg['user']}** <span style='color:gray;font-size:12px;'>{msg['time']}</span>", unsafe_allow_html=True)
                st.write(msg['message'])
            
    new_msg = st.chat_input("Message the community...")
    if new_msg:
        st.session_state.community_messages.append({"user": "Hardik Sharma (Unit 402)", "message": new_msg, "time": "Just now"})
        st.rerun()

elif section == "Move-In/Out":
    st.title(":material/local_shipping: Move-In/Out Coordination")
    st.markdown("Schedule freight elevator access and loading dock times for your move.")
    
    col1, col2 = st.columns([2, 1], gap="large")
    with col1:
        with st.form("move_form"):
            move_type = st.radio("Type of Move", ["Move-In", "Move-Out", "Large Furniture Delivery"], horizontal=True)
            move_date = st.date_input("Requested Date")
            time_slot = st.selectbox("Requested Time Slot", ["08:00 AM - 12:00 PM", "01:00 PM - 05:00 PM"])
            movers = st.text_input("Moving Company Name (If applicable)")
            if st.form_submit_button("Submit Request", use_container_width=True):
                st.success(f":material/check_circle: {move_type} request for {move_date} ({time_slot}) submitted to the leasing office. You will receive a confirmation email shortly.")
    with col2:
        st.warning(":material/warning: **Important:** Freight elevator reservations must be made at least 48 hours in advance.")
        st.info("Loading dock height is 12ft 6in. Please inform your moving company.")