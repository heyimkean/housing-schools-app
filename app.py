import streamlit as st
import pandas as pd
from sqlalchemy import create_engine, text

from search_logic import run_search
from mongo_logic import (
    save_favourite,
    get_favourites,
    delete_favourite,
    get_search_history,
    save_search,
)

# -------------------------------------------------------------------
# BASIC CONFIG
# -------------------------------------------------------------------
st.set_page_config(page_title="Housing & Schools", layout="wide")

# SQL DB connection (same as in search_logic.py)
engine = create_engine(
    "mysql+pymysql://root:kean3473@localhost:3306/housingDB",
    future=True
)

# -------------------------------------------------------------------
# AUTH / LOGIN
# -------------------------------------------------------------------
# Initialise auth flags
if "authenticated" not in st.session_state:
    st.session_state["authenticated"] = False
if "user_id" not in st.session_state:
    st.session_state["user_id"] = None

def show_login():
    """Simple login screen with one valid user."""
    st.title("Housing & Schools App – Login")

    st.write("Use the credentials given in your project brief.")
    with st.form("login_form", clear_on_submit=False):
        username = st.text_input("Username")
        password = st.text_input("Password", type="password")
        submitted = st.form_submit_button("Login")

    if submitted:
        if username == "dbproject" and password == "1234":
            st.session_state["authenticated"] = True
            st.session_state["user_id"] = username
            st.success("Login successful.")
            st.rerun()
        else:
            st.error("Invalid username or password.")

# If not logged in, only show the login form and stop
if not st.session_state["authenticated"]:
    show_login()
    st.stop()

# From here on, user is logged in
USER_ID = st.session_state["user_id"] or "anonymous"

# -------------------------------------------------------------------
# SESSION STATE FOR SEARCH
# -------------------------------------------------------------------
# These keep your last search results on screen even when ⭐ is clicked
if "last_query" not in st.session_state:
    st.session_state["last_query"] = ""
if "last_limit" not in st.session_state:
    st.session_state["last_limit"] = 400
if "last_flats" not in st.session_state:
    st.session_state["last_flats"] = None
if "last_schools" not in st.session_state:
    st.session_state["last_schools"] = None

# -------------------------------------------------------------------
# SIDEBAR
# -------------------------------------------------------------------
st.sidebar.write(f"Logged in as **{USER_ID}**")

mode = st.sidebar.selectbox(
    "Mode",
    [
        "Search",
        "Manage Housing (CRUD)",
        "Manage Schools (CRUD)",
        "Favourites & Search History (NoSQL)",
    ],
)

if st.sidebar.button("Logout"):
    st.session_state["authenticated"] = False
    st.session_state["user_id"] = None
    st.rerun()

# ===================================================================
# 1) SEARCH MODE  (MariaDB + MongoDB)
# ===================================================================
if mode == "Search":
    st.title("Housing & Schools Search")

    # Pre-fill with last query & limit from session_state
    query = st.text_input(
        "Search (e.g. 'Tampines Street 11' or 'Bukit Batok')",
        value=st.session_state.get("last_query", "")
    )
    limit = st.slider(
        "Max rows per section",
        min_value=50,
        max_value=1000,
        value=int(st.session_state.get("last_limit", 400)),
        step=50
    )

    # When user clicks Search, run query and store results in session_state
    if st.button("Search"):
        if query.strip():
            flats, schools = run_search(query, limit=limit)

            # save to session so future reruns (e.g. from ⭐) still have data
            st.session_state["last_query"] = query
            st.session_state["last_limit"] = limit
            st.session_state["last_flats"] = flats
            st.session_state["last_schools"] = schools

            # log this search into MongoDB
            try:
                save_search(
                    user_id=USER_ID,
                    query=query,
                    flats_count=int(len(flats)),
                    schools_count=int(len(schools)),
                )
            except Exception as e:
                st.warning(f"(Search logging failed: {e})")
        else:
            st.warning("Please enter a location to search.")

    # Always read from session_state to display current results
    flats = st.session_state.get("last_flats")
    schools = st.session_state.get("last_schools")
    current_query = st.session_state.get("last_query", "")

    if flats is None or schools is None or not current_query:
        st.write("Enter a location and click **Search** to see results.")
    else:
        # ================== HOUSING RESULTS ==================
        st.subheader(f"Housing results for: {current_query!r} (rows={len(flats)})")

        if flats.empty:
            st.write("No housing results found.")
        else:
            st.caption("Click ⭐ in the row to save that flat as a favourite.")

            # Only show first 50 rows with favourite buttons to keep UI manageable
            display_flats = flats.head(50)

            # Header row
            header_cols = st.columns([1, 2, 2, 2, 2, 2, 2, 2, 1])
            header_cols[0].write("**ID**")
            header_cols[1].write("**Town**")
            header_cols[2].write("**Block**")
            header_cols[3].write("**Street**")
            header_cols[4].write("**Type**")
            header_cols[5].write("**Storey**")
            header_cols[6].write("**Area (sqm)**")
            header_cols[7].write("**Price**")
            header_cols[8].write("**Fav**")

            for _, row in display_flats.iterrows():
                c = st.columns([1, 2, 2, 2, 2, 2, 2, 2, 1])
                c[0].write(int(row["flat_id"]))
                c[1].write(row["town"])
                c[2].write(row["block"])
                c[3].write(row["street_name_clean"])
                c[4].write(row["flat_type"])
                c[5].write(row["storey_range"])
                c[6].write(row["floor_area_sqm"])
                c[7].write(f"${row['resale_price']:,.0f}")
                if c[8].button("⭐", key=f"fav_flat_{row['flat_id']}"):
                    try:
                        save_favourite(
                            user_id=USER_ID,
                            listing_type="housing",
                            listing_id=int(row["flat_id"]),
                            snapshot=row.to_dict(),
                        )
                        st.success(f"Saved flat {int(row['flat_id'])} to favourites.")
                    except Exception as e:
                        st.error(f"Failed to save favourite: {e}")

        # ================== SCHOOL RESULTS ==================
        st.subheader(f"School results for: {current_query!r} (rows={len(schools)})")

        if schools.empty:
            st.write("No schools found.")
        else:
            st.caption("Click ⭐ in the row to save that school as a favourite.")

            display_schools = schools.head(50)

            # Header row
            header_cols = st.columns([1, 3, 2, 3, 2, 2, 1])
            header_cols[0].write("**ID**")
            header_cols[1].write("**Name**")
            header_cols[2].write("**Level**")
            header_cols[3].write("**Address**")
            header_cols[4].write("**Town**")
            header_cols[5].write("**Nearest MRT**")
            header_cols[6].write("**Fav**")

            for _, row in display_schools.iterrows():
                c = st.columns([1, 3, 2, 3, 2, 2, 1])
                c[0].write(int(row["school_id"]))
                c[1].write(row["school_name"])
                c[2].write(row["level"])
                c[3].write(row["clean_address"])
                c[4].write(row["town"])
                c[5].write(row["nearest_mrt"])
                if c[6].button("⭐", key=f"fav_school_{row['school_id']}"):
                    try:
                        save_favourite(
                            user_id=USER_ID,
                            listing_type="school",
                            listing_id=int(row["school_id"]),
                            snapshot=row.to_dict(),
                        )
                        st.success(
                            f"Saved school {int(row['school_id'])} to favourites."
                        )
                    except Exception as e:
                        st.error(f"Failed to save favourite: {e}")

# ===================================================================
# 2) HOUSING CRUD (pure SQL)
# ===================================================================
elif mode == "Manage Housing (CRUD)":
    st.title("Manage Housing Records (MariaDB CRUD)")

    action = st.radio(
        "Choose action",
        ["Create new flat (INSERT)", "View flat by ID (SELECT)",
         "Update resale price (UPDATE)", "Delete flat (DELETE)"]
    )

    # ----- CREATE -----
    if action == "Create new flat (INSERT)":
        st.markdown("### INSERT INTO housing ...")

        with st.form("create_flat_form"):
            month = st.text_input("Month (YYYY-MM)", "2024-01")
            town = st.text_input("Town", "TAMPINES")
            flat_type = st.text_input("Flat type", "4 ROOM")
            block = st.text_input("Block", "123")
            street_name = st.text_input("Street name (raw)", "TAMPINES ST 11")
            street_name_clean = st.text_input("Street name (clean)", "Tampines Street 11")
            storey_range = st.text_input("Storey range", "10 TO 12")
            floor_area_sqm = st.number_input("Floor area (sqm)", min_value=0.0, value=90.0)
            remaining_lease = st.text_input("Remaining lease", "80 years")
            resale_price = st.number_input("Resale price", min_value=0.0, value=500000.0, step=1000.0)
            postal = st.text_input("Postal (optional)", "")

            submitted = st.form_submit_button("INSERT row into housing")
            if submitted:
                sql = text("""
                    INSERT INTO housing (
                        month, town, flat_type, block, street_name, street_name_clean,
                        storey_range, floor_area_sqm, remaining_lease, resale_price, postal
                    )
                    VALUES (
                        :month, :town, :flat_type, :block, :street_name, :street_name_clean,
                        :storey_range, :floor_area_sqm, :remaining_lease, :resale_price, :postal
                    )
                """)
                params = {
                    "month": month,
                    "town": town,
                    "flat_type": flat_type,
                    "block": block,
                    "street_name": street_name,
                    "street_name_clean": street_name_clean,
                    "storey_range": storey_range,
                    "floor_area_sqm": float(floor_area_sqm),
                    "remaining_lease": remaining_lease,
                    "resale_price": float(resale_price),
                    "postal": postal or None,
                }

                with engine.begin() as conn:
                    result = conn.execute(sql, params)
                    new_id = result.lastrowid

                st.success(f"Inserted new flat with property_id = {new_id}")

    # ----- READ -----
    elif action == "View flat by ID (SELECT)":
        st.markdown("### SELECT * FROM housing WHERE property_id = ?")

        pid = st.number_input("property_id", min_value=1, step=1)
        if st.button("Run SELECT"):
            sql = text("SELECT * FROM housing WHERE property_id = :pid")
            with engine.begin() as conn:
                df = pd.read_sql(sql, conn, params={"pid": int(pid)})
            if df.empty:
                st.warning("No flat found with that ID.")
            else:
                st.dataframe(df)

    # ----- UPDATE -----
    elif action == "Update resale price (UPDATE)":
        st.markdown("### UPDATE housing SET resale_price = ? WHERE property_id = ?")

        pid = st.number_input("property_id to update", min_value=1, step=1)
        new_price = st.number_input("New resale price", min_value=0.0, step=1000.0)

        if st.button("Run UPDATE"):
            sql = text("""
                UPDATE housing
                SET resale_price = :price
                WHERE property_id = :pid
            """)
            with engine.begin() as conn:
                conn.execute(sql, {"price": float(new_price), "pid": int(pid)})
            st.success("Resale price updated (if ID existed).")

    # ----- DELETE -----
    elif action == "Delete flat (DELETE)":
        st.markdown("### DELETE FROM housing WHERE property_id = ?")

        pid = st.number_input("property_id to delete", min_value=1, step=1)
        if st.button("Run DELETE"):
            sql = text("DELETE FROM housing WHERE property_id = :pid")
            with engine.begin() as conn:
                conn.execute(sql, {"pid": int(pid)})
            st.success("Flat deleted (if ID existed).")

# ===================================================================
# 3) SCHOOLS CRUD (pure SQL)
# ===================================================================
elif mode == "Manage Schools (CRUD)":
    st.title("Manage School Records (MariaDB CRUD)")

    action = st.radio(
        "Choose action",
        ["Create new school (INSERT)", "View school by ID (SELECT)",
         "Update school name (UPDATE)", "Delete school (DELETE)"]
    )

    # ----- CREATE -----
    if action == "Create new school (INSERT)":
        st.markdown("### INSERT INTO schools ...")

        with st.form("create_school_form"):
            town = st.text_input("Town", "TAMPINES")
            school_name = st.text_input("School name", "ABC PRIMARY SCHOOL")
            level = st.text_input("Level", "PRIMARY")
            clean_address = st.text_input("Clean address", "Tampines Street 11")
            postal = st.text_input("Postal (optional)", "")
            nearest_mrt = st.text_input("Nearest MRT (optional)", "")

            submitted = st.form_submit_button("INSERT row into schools")
            if submitted:
                sql = text("""
                    INSERT INTO schools (
                        town, school_name, level, clean_address, postal, nearest_mrt
                    )
                    VALUES (
                        :town, :school_name, :level, :clean_address, :postal, :nearest_mrt
                    )
                """)
                params = {
                    "town": town,
                    "school_name": school_name,
                    "level": level,
                    "clean_address": clean_address,
                    "postal": postal or None,
                    "nearest_mrt": nearest_mrt or None,
                }
                with engine.begin() as conn:
                    result = conn.execute(sql, params)
                    new_id = result.lastrowid

                st.success(f"Inserted new school with school_id = {new_id}")

    # ----- READ -----
    elif action == "View school by ID (SELECT)":
        st.markdown("### SELECT * FROM schools WHERE school_id = ?")

        sid = st.number_input("school_id", min_value=1, step=1)
        if st.button("Run SELECT"):
            sql = text("SELECT * FROM schools WHERE school_id = :sid")
            with engine.begin() as conn:
                df = pd.read_sql(sql, conn, params={"sid": int(sid)})
            if df.empty:
                st.warning("No school found with that ID.")
            else:
                st.dataframe(df)

    # ----- UPDATE -----
    elif action == "Update school name (UPDATE)":
        st.markdown("### UPDATE schools SET school_name = ? WHERE school_id = ?")

        sid = st.number_input("school_id to update", min_value=1, step=1)
        new_name = st.text_input("New school name")

        if st.button("Run UPDATE"):
            sql = text("""
                UPDATE schools
                SET school_name = :name
                WHERE school_id = :sid
            """)
            with engine.begin() as conn:
                conn.execute(sql, {"name": new_name, "sid": int(sid)})
            st.success("School name updated (if ID existed).")

    # ----- DELETE -----
    elif action == "Delete school (DELETE)":
        st.markdown("### DELETE FROM schools WHERE school_id = ?")

        sid = st.number_input("school_id to delete", min_value=1, step=1)
        if st.button("Run DELETE"):
            sql = text("DELETE FROM schools WHERE school_id = :sid")
            with engine.begin() as conn:
                conn.execute(sql, {"sid": int(sid)})
            st.success("School deleted (if ID existed).")

# ===================================================================
# 4) FAVOURITES & SEARCH HISTORY (MongoDB)
# ===================================================================
elif mode == "Favourites & Search History (NoSQL)":
    st.title("Favourites & Search History (MongoDB)")

    # track which favourite is currently selected
    if "selected_fav" not in st.session_state:
        st.session_state["selected_fav"] = None

    st.markdown("## ⭐ Favourites")

    try:
        favs = get_favourites(USER_ID)
    except Exception as e:
        favs = []
        st.error(f"Failed to load favourites: {e}")

    if not favs:
        st.write("No favourites saved yet. Go to **Search** and click ⭐ to add some.")
    else:
        for fav in favs:
            snap = fav.get("snapshot", {})
            listing_type = fav.get("listing_type", "unknown")
            fav_id = str(fav.get("_id"))

            # nice label for the button
            if listing_type == "housing":
                label = (
                    f"[Flat {snap.get('flat_id')}] "
                    f"{snap.get('town')} {snap.get('block')} {snap.get('street_name_clean')} "
                    f"– ${snap.get('resale_price')}"
                )
            elif listing_type == "school":
                label = (
                    f"[School {snap.get('school_id')}] "
                    f"{snap.get('school_name')} ({snap.get('level')}) – "
                    f"{snap.get('clean_address')}"
                )
            else:
                label = f"Unknown listing type – raw: {snap}"

            cols = st.columns([7, 1])
            # clicking label selects the favourite to view details
            with cols[0]:
                if st.button(label, key=f"view_fav_{fav_id}"):
                    st.session_state["selected_fav"] = {
                        "listing_type": listing_type,
                        "snapshot": snap,
                    }
            # delete button
            with cols[1]:
                if st.button("🗑 Delete", key=f"del_fav_{fav_id}"):
                    try:
                        delete_favourite(USER_ID, fav_id)
                        st.rerun()
                    except Exception as e:
                        st.error(f"Failed to delete favourite: {e}")

    # ---- details of the selected favourite ----
    selected = st.session_state.get("selected_fav")
    if selected:
        st.markdown("---")
        st.subheader("Selected favourite details")

        snap = selected["snapshot"]
        listing_type = selected["listing_type"]

        df = pd.DataFrame([snap])

        if listing_type == "housing":
            st.markdown("**Housing listing**")
        elif listing_type == "school":
            st.markdown("**School listing**")
        else:
            st.markdown("**Listing (unknown type)**")

        st.dataframe(df)

    # -----------------------------------------------------------
    # SEARCH HISTORY
    # -----------------------------------------------------------
    st.markdown("---")
    st.markdown("## 🔍 Search History")

    try:
        history = get_search_history(USER_ID)
    except Exception as e:
        history = []
        st.error(f"Failed to load search history: {e}")

    if not history:
        st.write("No searches logged yet.")
    else:
        hist_df = pd.DataFrame(history)
        if "searched_at" in hist_df.columns:
            hist_df = hist_df.sort_values("searched_at", ascending=False)
        st.dataframe(hist_df)
