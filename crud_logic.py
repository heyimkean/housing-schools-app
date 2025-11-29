# crud_logic.py
import pandas as pd
from sqlalchemy import create_engine, text

# same URL as in search_logic.py
engine = create_engine(
    "mysql+pymysql://root:your_password@localhost:3306/housingDB",
    future=True
)

# ===================== HOUSING CRUD =====================

def create_flat(
    month,
    town,
    flat_type,
    block,
    street_name,
    street_name_clean,
    storey_range,
    floor_area_sqm,
    remaining_lease,
    resale_price,
    postal=None,
):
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
        "postal": postal,
    }
    with engine.begin() as conn:
        result = conn.execute(sql, params)
        new_id = result.lastrowid
    return new_id


def read_flat(property_id: int) -> pd.DataFrame:
    sql = text("SELECT * FROM housing WHERE property_id = :pid")
    with engine.begin() as conn:
        df = pd.read_sql(sql, conn, params={"pid": property_id})
    return df


def update_flat_price(property_id: int, new_price: float):
    sql = text("""
        UPDATE housing
        SET resale_price = :price
        WHERE property_id = :pid
    """)
    with engine.begin() as conn:
        conn.execute(sql, {"price": float(new_price), "pid": property_id})


def delete_flat(property_id: int):
    sql = text("DELETE FROM housing WHERE property_id = :pid")
    with engine.begin() as conn:
        conn.execute(sql, {"pid": property_id})


# ===================== SCHOOLS CRUD =====================

def create_school(
    town,
    school_name,
    level,
    clean_address,
    postal=None,
    nearest_mrt=None,
):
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
        "postal": postal,
        "nearest_mrt": nearest_mrt,
    }
    with engine.begin() as conn:
        result = conn.execute(sql, params)
        new_id = result.lastrowid
    return new_id


def read_school(school_id: int) -> pd.DataFrame:
    sql = text("SELECT * FROM schools WHERE school_id = :sid")
    with engine.begin() as conn:
        df = pd.read_sql(sql, conn, params={"sid": school_id})
    return df


def update_school_name(school_id: int, new_name: str):
    sql = text("""
        UPDATE schools
        SET school_name = :name
        WHERE school_id = :sid
    """)
    with engine.begin() as conn:
        conn.execute(sql, {"name": new_name, "sid": school_id})


def delete_school(school_id: int):
    sql = text("DELETE FROM schools WHERE school_id = :sid")
    with engine.begin() as conn:
        conn.execute(sql, {"sid": school_id})
