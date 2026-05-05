import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import time
import re

# -----------------------
# PAGE CONFIGURATION
# -----------------------
st.set_page_config(
    page_title="Resource Utilization Dashboard",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

# -----------------------
# PREMIUM CSS STYLING
# -----------------------
st.markdown("""
<style>
    /* Fade animation for smooth loading */
    .fade-in {
        animation: fadeIn 0.8s ease-in-out;
    }
    @keyframes fadeIn {
        from { opacity: 0; transform: translateY(10px); }
        to { opacity: 1; transform: translateY(0); }
    }

    /* Clean up default padding */
    .block-container {
        padding-top: 2rem;
        padding-bottom: 2rem;
    }
    
    /* Executive Summary Box - Adaptive for Light/Dark Mode */
    .exec-summary {
        background-color: rgba(14, 165, 233, 0.1);
        padding: 20px;
        border-radius: 10px;
        border-left: 6px solid #0ea5e9;
        margin-bottom: 20px;
    }
</style>
""", unsafe_allow_html=True)

# -----------------------
# SIDEBAR CONTROLS
# -----------------------
with st.sidebar:
    st.image("https://cdn-icons-png.flaticon.com/512/3061/3061341.png", width=60) # Placeholder generic icon
    st.title("Settings & Filters")
    st.markdown("---")
    
    data_source = st.radio("Select Data Source", ["📂 Excel Upload", "🔗 Google Sheet Link"])
    
    uploaded_file = None
    g_sheet_url = None
    
    if data_source == "📂 Excel Upload":
        uploaded_file = st.file_uploader("Upload Resource Excel", type=["xlsx"])
    else:
        g_sheet_url = st.text_input("Paste Google Sheet Link", placeholder="https://docs.google.com/spreadsheets/d/...")
        st.caption("⚠️ Ensure the sheet access is set to **'Anyone with the link can view'**.")
    
    st.markdown("---")
    st.caption("Dashboard Version 2.0 | Management View")

# -----------------------
# MAIN DASHBOARD HEADER
# -----------------------
st.title("📊 Resource Utilization Dashboard")
st.markdown("### 🚀 Executive Management View")

if not uploaded_file and not g_sheet_url:
    st.info("👈 Please upload an Excel file or provide a Google Sheet link in the sidebar to generate the dashboard.")
    st.stop()

# -----------------------
# DATA PROCESSING
# -----------------------
@st.cache_resource
def process_excel(source, is_url=False):
    if is_url:
        # Convert Google Sheet URL to direct Excel download link
        match = re.search(r'/d/([a-zA-Z0-9-_]+)', source)
        if match:
            sheet_id = match.group(1)
            export_url = f"https://docs.google.com/spreadsheets/d/{sheet_id}/export?format=xlsx"
            return pd.ExcelFile(export_url)
        else:
            return None
    else:
        return pd.ExcelFile(source)

try:
    if data_source == "📂 Excel Upload" and uploaded_file:
        xls = process_excel(uploaded_file, is_url=False)
    elif data_source == "🔗 Google Sheet Link" and g_sheet_url:
        with st.spinner("Fetching data from Google Drive..."):
            xls = process_excel(g_sheet_url, is_url=True)
            if xls is None:
                st.error("❌ Invalid Google Sheet URL format. Please check the link.")
                st.stop()
except Exception as e:
    st.error(f"❌ Error loading data. If using a Google Sheet, ensure it is publicly shared. Details: {e}")
    st.stop()

with st.sidebar:
    selected_sheets = st.multiselect(
        "📅 Select Months to Analyze",
        xls.sheet_names,
        default=xls.sheet_names[:2] if len(xls.sheet_names) > 1 else xls.sheet_names
    )

if not selected_sheets:
    st.warning("⚠️ Please select at least one month in the sidebar.")
    st.stop()

monthly_summary = {}
monthly_data = {}

# Process each sheet
for sheet in selected_sheets:
    df = pd.read_excel(xls, sheet_name=sheet)
    df.columns = df.columns.str.strip()
    df = df.loc[:, ~df.columns.str.contains("^Unnamed")]

    date_col = next((c for c in df.columns if "date" in c.lower()), None)
    if not date_col:
        continue

    df['Date'] = pd.to_datetime(df[date_col], errors='coerce')

    def num(col):
        return pd.to_numeric(df[col], errors='coerce').fillna(0) if col in df.columns else 0

    df['Total Resourses'] = num('Total Resourses')
    df['Sup_Total'] = num('Sup') + num('Additional-Sup')
    df['Tech_Total'] = num('Tech') + num('Additional-Tech')

    # Smart event filter
    def is_event_column(col):
        col_lower = col.strip().lower()
        exclude_keywords = [
            "date", "total", "sup", "tech", "license", "licen", 
            "4k", "dolby", "additional", "resourse", "resource"
        ]
        return not any(k in col_lower for k in exclude_keywords)

    event_columns = [col for col in df.columns if is_event_column(col)]

    def get_events(row):
        events = []
        for col in event_columns:
            val = pd.to_numeric(row[col], errors='coerce')
            if pd.notna(val) and val > 0:
                events.append(col)
        return ", ".join(events) if events else "Standard Operations"

    df['Events'] = df.apply(get_events, axis=1)

    # Hover text for interactive charts
    df['Hover_Text'] = df['Date'].dt.strftime('%Y-%m-%d') + "<br>Events: " + df['Events']

    monthly_data[sheet] = df
    monthly_summary[sheet] = {
        "Max Resources": int(df['Total Resourses'].max()),
        "Avg Resources": int(df['Total Resourses'].mean()),
        "Total Supervisor Days": int(df['Sup_Total'].sum()),
        "Total Tech Days": int(df['Tech_Total'].sum())
    }

summary_df = pd.DataFrame(monthly_summary).T.reset_index()
summary_df.rename(columns={"index": "Month"}, inplace=True)

# -----------------------
# TAB LAYOUT
# -----------------------
tab1, tab2, tab3 = st.tabs(["🌐 Multi-Month Overview", "🔍 Monthly Deep Dive", "📋 Raw Data & Exports"])

# ==========================================
# TAB 1: MULTI-MONTH OVERVIEW
# ==========================================
with tab1:
    st.markdown('<div class="fade-in">', unsafe_allow_html=True)
    
    best_month = summary_df.loc[summary_df['Max Resources'].idxmax()]
    
    # High-level KPIs
    col1, col2, col3 = st.columns(3)
    col1.metric("🏆 Peak Performing Month", best_month['Month'], f"{best_month['Max Resources']} Resources")
    col2.metric("📈 Average Peak across Months", f"{int(summary_df['Max Resources'].mean())}")
    col3.metric("📅 Months Analyzed", len(summary_df))
    
    st.markdown("---")
    
    # Month Comparison Chart (Plotly)
    st.subheader("📊 Maximum Resource Load by Month")
    fig_bar = px.bar(
        summary_df, 
        x='Month', 
        y='Max Resources', 
        text='Max Resources',
        color='Max Resources',
        color_continuous_scale='Blues'
    )
    fig_bar.update_traces(textposition='outside', marker_line_color='rgb(8,48,107)', marker_line_width=1.5)
    fig_bar.update_layout(showlegend=False, margin=dict(t=20, b=20, l=0, r=0), height=400)
    st.plotly_chart(fig_bar, use_container_width=True)
    
    st.markdown('</div>', unsafe_allow_html=True)

# ==========================================
# TAB 2: MONTHLY DEEP DIVE
# ==========================================
with tab2:
    st.markdown('<div class="fade-in">', unsafe_allow_html=True)
    
    col_sel, _ = st.columns([1, 2])
    with col_sel:
        selected_month = st.selectbox("🎯 Select Month for Deep Dive", selected_sheets)
    
    df = monthly_data[selected_month]
    max_res = int(df['Total Resourses'].max())
    avg_res = int(df['Total Resourses'].mean())
    peak_row = df.loc[df['Total Resourses'].idxmax()]
    
    # Executive Summary Box
    st.markdown(f"""
    <div class="exec-summary">
        <h3 style='margin-top: 0; color: #0ea5e9;'>📌 {selected_month} Executive Summary</h3>
        <p style='font-size: 16px;'>
            The resource load peaked at <b>{max_res}</b> on <b>{peak_row['Date'].strftime('%B %d, %Y')}</b>, 
            driven primarily by: <b>{peak_row['Events']}</b>.<br>
            The average daily utilization was <b>{avg_res}</b> resources, resulting in a max capacity spike of 
            <b>{round(max_res/avg_res, 1) if avg_res else 0}x</b> normal operating levels.
        </p>
    </div>
    """, unsafe_allow_html=True)

    # Monthly KPIs
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Maximum Load", max_res)
    m2.metric("Average Load", avg_res)
    m3.metric("Load Spike Factor", f"{round(max_res/avg_res, 1) if avg_res else 0}x")
    
    # Alert Logic
    threshold = avg_res * 1.5
    overload_count = len(df[df['Total Resourses'] > threshold])
    m4.metric("High Load Days Alert", overload_count, "Days > 1.5x Avg", delta_color="inverse")

    st.markdown("---")

    # Interactive Trend Line & Breakdown
    c_chart, c_pie = st.columns([7, 3])
    
    with c_chart:
        st.subheader("📈 Daily Utilization Trend")
        fig_line = px.area(
            df, 
            x='Date', 
            y='Total Resourses', 
            hover_name='Hover_Text',
            markers=True,
            color_discrete_sequence=['#0ea5e9']
        )
        # Highlight peak point
        fig_line.add_scatter(
            x=[peak_row['Date']], 
            y=[max_res], 
            mode='markers+text', 
            marker=dict(color='#ef4444', size=12, symbol='star'),
            text=["Peak"],
            textposition="top center",
            name="Peak Day",
            hoverinfo="skip"
        )
        fig_line.update_layout(margin=dict(t=20, b=20, l=0, r=0), height=350, showlegend=False)
        st.plotly_chart(fig_line, use_container_width=True)

    with c_pie:
        st.subheader("👥 Resource Split")
        total_sup = df['Sup_Total'].sum()
        total_tech = df['Tech_Total'].sum()
        
        if total_sup > 0 or total_tech > 0:
            fig_pie = px.pie(
                names=['Supervisors', 'Technicians'], 
                values=[total_sup, total_tech],
                hole=0.6,
                color_discrete_sequence=['#6366f1', '#10b981']
            )
            fig_pie.update_layout(margin=dict(t=20, b=20, l=0, r=0), height=350)
            st.plotly_chart(fig_pie, use_container_width=True)
        else:
            st.info("No Supervisor/Tech split data available for this month.")

    # Top 5 Days Table
    st.subheader("🔥 Top 5 Highest Utilization Days")
    top5 = df.sort_values('Total Resourses', ascending=False).head(5)
    st.dataframe(
        top5[['Date', 'Total Resourses', 'Events', 'Sup_Total', 'Tech_Total']].style.background_gradient(cmap='Reds', subset=['Total Resourses']),
        use_container_width=True,
        hide_index=True
    )
    
    st.markdown('</div>', unsafe_allow_html=True)

# ==========================================
# TAB 3: RAW DATA & EXPORTS
# ==========================================
with tab3:
    st.markdown('<div class="fade-in">', unsafe_allow_html=True)
    st.subheader(f"📋 Complete Dataset: {selected_month}")
    
    # Download button for processed data
    csv = df.to_csv(index=False).encode('utf-8')
    st.download_button(
        label="⬇️ Download Processed Data (CSV)",
        data=csv,
        file_name=f"resource_data_{selected_month}.csv",
        mime="text/csv",
        type="primary"
    )
    
    st.dataframe(df.sort_values('Date', ascending=False), use_container_width=True, hide_index=True)
    st.markdown('</div>', unsafe_allow_html=True)