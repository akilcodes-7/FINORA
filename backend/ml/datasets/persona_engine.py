"""
FINORA Multi-Demographic Financial Persona & Narrative Engine
Generates realistic, temporally coherent, highly diverse financial transactions
across diverse demographic personas, occupational contexts, payment rails,
and authentic bank narration conventions.
"""

import random
import re
from datetime import date, timedelta
from typing import List, Dict, Any, Tuple

# --- REGIONAL CITIES & DISTRICTS ---
INDIAN_CITIES = [
    "MUMBAI", "PUNE", "NAGPUR", "NASHIK", "AURANGABAD", "KOLHAPUR", "SOLAPUR",
    "BANGALORE", "MYSORE", "HUBLI", "BELGAUM", "MANGALORE", "SHIVAMOGGA",
    "HYDERABAD", "WARANGAL", "NIZAMABAD", "KARIMNAGAR", "KHAMMAM",
    "CHENNAI", "COIMBATORE", "MADURAI", "TIRUCHIRAPPALLI", "SALEM", "ERODE",
    "DELHI", "NOIDA", "GURGAON", "FARIDABAD", "GHAZIABAD",
    "KOLKATA", "HOWRAH", "SILIGURI", "ASANSOL", "DURGAPUR",
    "JAIPUR", "JODHPUR", "UDAIPUR", "KOTA", "BIKANER", "ALWAR",
    "AHMEDABAD", "SURAT", "VADODARA", "RAJKOT", "BHAVNAGAR", "ANAND",
    "LUCKNOW", "KANPUR", "VARANASI", "PRAYAGRAJ", "AGRA", "BAREILLY", "MEERUT",
    "PATNA", "GAYA", "BHAGALPUR", "MUZAFFARPUR", "PURNEA",
    "BHOPAL", "INDORE", "GWALIOR", "JABALPUR", "UJJAIN",
    "CHANDIGARH", "LUDHIANA", "AMRITSAR", "JALANDHAR", "PATIALA", "BATHINDA",
    "KOCHI", "THIRUVANANTHAPURAM", "KOZHIKODE", "THRISSUR",
    "BHUBANESWAR", "CUTTACK", "ROURKELA", "SAMBALPUR",
    "GUWAHATI", "SILCHAR", "DIBRUGARH", "JORHAT"
]

US_GLOBAL_CITIES = [
    "NEW YORK", "SAN FRANCISCO", "LOS ANGELES", "CHICAGO", "AUSTIN", "SEATTLE",
    "BOSTON", "DENVER", "MIAMI", "ATLANTA", "DALLAS", "PORTLAND", "LONDON", "SINGAPORE"
]

# --- AGRICULTURAL SECTOR ENTITIES (12 SUB-DOMAINS, 150+ MERCHANTS) ---
AGRI_CATALOG = {
    "Seeds": [
        "MAHYCO SEED DISTRIBUTOR", "KAVERI SEED COMPANY", "RASI HYBRID SEEDS", "SYNGENTA INDIA SEEDS",
        "BAYER CROP SCIENCE HYBRID", "NUZIVEEDU SEEDS LTD", "ADVANTA GOLDEN SEEDS", "PIONEER HI-BRED SEEDS",
        "ANKUR SEEDS BHANDAR", "JK AGRI GENETICS SEEDS", "KISAN SEED AGENCY", "NATIONAL SEEDS CORP NSC",
        "SHRIRAM FARM SEEDS", "NIRMAL SEEDS AGENCY", "GANGA KAVERI SEED STORE", "BIOSEED RESEARCH INDIA",
        "KRISHAK BHARATI SEED HUB", "AJEET SEEDS DISTRIBUTOR", "DHANUKA SEED CARE", "SWARNA HYBRID SEEDS"
    ],
    "Fertilizers": [
        "IFFCO KISAN SEVA KENDRA", "KRIBHCO AGRO FERTILIZERS", "COROMANDEL GROMOR CENTER", "CHAMBAL UTTAM FERTILIZERS",
        "NATIONAL FERTILIZERS NFL", "DEEPAK MAHADHAN AGRO", "ZUARI AGRO CHEMICALS", "GSFC FERTILIZER DEPOT",
        "PARADEEP PHOSPHATES AGRO", "RCF UREA & DAP DEPOT", "MCF MANGALA FERTILIZERS", "SPIC AGRO FERTILIZER",
        "NAGARJUNA FERTILIZERS", "GODREJ AGROVET FERTILIZERS", "TATA PARAS AGRO DEPOT", "RAMA PHOSPHATES RETAIL",
        "KHETI BADI FERTILIZER STORE", "VILLAGE COOP FERTILIZER SOCIETY"
    ],
    "Pesticides": [
        "UPL CROP PROTECTION", "BAYER CROP PESTICIDES", "RALLIS TATA AGRO CHEMICALS", "DHANUKA AGRITECH PEST CONTROL",
        "PI INDUSTRIES AGROCARE", "INSECTICIDES INDIA LTD", "BHARAT RASAYAN AGRO", "SUMITOMO CHEMICAL AGRO",
        "EXCEL CROP CARE STORE", "INDOFIL INDUSTRIES PEST", "CRYSTAL CROP AGRO PROTECTION", "GHARDA CHEMICALS AGRO",
        "MEGHMANI ORGANICS AGRO", "BEST AGROLIFE CHEMICALS", "WILLOWOOD AGRO CARE", "KISAN AGRO PESTICIDE MART"
    ],
    "Irrigation": [
        "JAIN IRRIGATION DRIP SYSTEMS", "NETAFIM AGRO DRIP SOLUTIONS", "FINOLEX AGRO PIPES & FITTINGS",
        "CAPTAIN POLYPLAST IRRIGATION", "SUPREME AGRO DRIP PIPES", "KIRLOSKAR PUMPSET SERVICE",
        "CRI PUMPS AGRO SERVICE", "FALCON DRIP LATERAL FITTINGS", "TEXMO BOREWELL PUMP MART",
        "SHAKTI SOLAR AGRI PUMP", "CROMPTON AGRO SUBMERSIBLE", "CANAL IRRIGATION WATER DEPT",
        "TUBEWELL BORING & CASING PIPES", "VILLAGE SPRINKLER SYSTEM REPAIR"
    ],
    "Equipment Repair & Spares": [
        "MAHINDRA TRACTOR WORKSHOP", "JOHN DEERE AGRO SERVICE CARE", "SWARAJ TRACTOR SERVICE STN",
        "SONALIKA TRACTOR SPARES", "ESCORTS FARMTRAC REPAIR", "TAFE MASSEY FERGUSON SPARES",
        "NEW HOLLAND AGRO SERVICE", "EICHER TRACTOR WORKSHOP", "LOCAL HARVESTER BLADE REPAIR",
        "ROTAVATOR BLADES & PULLEY SHOP", "THRESHER V-BELT & GEAR WORKSHOP", "AGRI IMPLEMENT WELDING WORKS",
        "DIESEL ENGINE PUMPREPAIR SHED", "TRACTOR TYRE RETREADING MART"
    ],
    "Tractor & Diesel": [
        "IOCL KISAN SEVA KENDRA DIESEL", "BPCL RURAL AGRO DIESEL PUMP", "HPCL HIGHWAY TRACTOR DIESEL",
        "NAYARA ENERGY RURAL PUMP", "RELIANCE AGRO PETROLEUM", "VILLAGE COOPERATIVE DIESEL POINT",
        "SHELL RURAL TRACTOR DIESEL", "TRACTOR LUBRICANTS & CASTROL AGRO"
    ],
    "Agricultural Labor": [
        "CASUAL HARVESTING CREW CASH WAGE", "PADDY TRANSPLANTATION LABOUR WAGE", "COTTON PICKING DAILY CASH WAGE",
        "WHEAT THRESHING CREW PAYMENT", "SUGARCANE CUTTING GANG LABOUR", "SOWING & WEEDING DAILY WAGE",
        "PESTICIDE SPRAYER DAY LABOUR", "TRACTOR DRIVER DAILY BATA CASH", "BOREWELL LABOUR WAGES",
        "FIELD BUNDING & DRAINAGE LABOUR", "GRAIN BAGGING & LOADING LABOUR"
    ],
    "Dairy & Livestock": [
        "AMUL VILLAGE MILK COOPERATIVE", "MOTHER DAIRY CHILLING CENTER", "NANDINI MILK PRODUCER UNION",
        "PARAG MILK FOODS COLLECTION", "HATSUN AGRO MILK COLLECTION", "HERITAGE FOODS BULK COOLER",
        "SARAS DAIRY VILLAGE MILK SOC", "SUDHA DAIRY COOPERATIVE", "VERKA MILK COLLECTION POINT",
        "AAVIN DAIRY MILK SOCIETY", "GODREJ CATTLE FEED AGROVET", "KAPILA PASHU AAHAR DEPOT",
        "VILLAGE VET CLINIC MEDICINES"
    ],
    "Produce Markets & APMC Mandis": [
        "APMC AZADPUR MANDI AUCTION", "APMC VASHI NAVI MUMBAI TRADER", "APMC LASALGAON ONION MARKET",
        "APMC GUNTUR CHILLI YARD", "APMC KHANNA GRAIN MARKET", "APMC UNJHA CUMIN AUCTION",
        "APMC NEEMUCH AGRO COMMODITY", "APMC INDORE GRAIN MANDI", "APMC WARANGAL AGRI MARKET",
        "APMC RAJKOT COMMODITY YARD", "APMC ABOHAR COTTON MARKET", "APMC SHIMLA APPLE MANDI",
        "APMC MOGA WHEAT MARKET", "APMC KURNOOL GROUNDNUT YARD", "APMC KOLHAPUR JAGGERY MARKET",
        "LOCAL GRAMIN HAAT PRODUCE TRADER"
    ],
    "Warehousing": [
        "CENTRAL WAREHOUSING CORP CWC", "STATE WAREHOUSING CORP SWC", "NBHC AGRO WAREHOUSE DEPOT",
        "STAR AGRI WAREHOUSING LOGISTICS", "SLCM AGRO COMMODITY STORAGE", "ADANI AGRI SILO STORAGE",
        "KISAN COLD STORAGE & ICE FACTORY", "SHRIRAM MULTI-CROP COLD STORAGE", "GRAMIN BHANDARAN GODOWN",
        "COOPERATIVE ONION CHAWL STORAGE"
    ],
    "Transport": [
        "TRACTOR TROLLEY MANDI HAULAGE", "BOLERO MAXI TRUCK AGRO FREIGHT", "TATA ACE CHOTA HATHI PRODUCE FREIGHT",
        "ASHOK LEYLAND DOST AGRO TRANSPORT", "EICHER CANTER MANDI TRANSPORT", "VILLAGE PRODUCE TEMPO FREIGHT",
        "MANDI TRUCKERS UNION CHARGES"
    ],
    "Agricultural Supplies": [
        "SILPAULIN TARPAULIN SHEETS DEPOT", "GREEN AGRO SHADE NET HOUSE", "TATA WIRON BARBED FENCING WIRE",
        "ASPEE AGRO SPRAY PUMPS STORE", "KISAN PVC SUCTION PIPES", "SUPREME HARVEST PLASTIC CRATES",
        "GUNNY BAGS & JUTE SACKS PACKING", "DRIP LATERAL TUBES & VALVES", "AGRO MULCHING FILM & ROLLS",
        "PHEROMONE TRAPS & LURES AGRO MART"
    ]
}

# --- OTHER SECTOR MERCHANTS ---
KIRANA_MERCHANTS = [
    "SHREE GANESH KIRANA STORE", "MAHALAXMI PROVISION STORE", "APNA BAZAR KIRANA", "BALAJI GENERAL STORE",
    "JAI MAA DURGA PROVISIONS", "KRISHNA KIRANA & GRAINS", "LAXMI NARAYAN GENERAL STORE", "GUPTA BROTHERS KIRANA",
    "RAMDEV GENERAL STORE", "SWAMI SAMARTH PROVISIONS", "PATEL PROVISION MART", "SHIV SHAKTI KIRANA",
    "NEW BOMBAY PROVISION STORES", "JAI HIND GENERAL STORES", "ROYAL PROVISION STORE"
]

CANTEEN_TEA_MERCHANTS = [
    "SHARMA CHAI NASHTA STALL", "GUPTA JI TEA & MAGGI CORNER", "COLLEGE ROAD CANTEEN", "CHAI SUTTA BAR CAFE",
    "TAPRI SPECIAL MASALA CHAI", "RAJU OMLETTE & TEA CENTER", "CAMPUS TAPRI & SNACKS", "STATION CHAI POINT",
    "SHREE SAI FAST FOOD & CHAI", "MITHAI & TEA JUNCTION", "ANAND TEA STALL", "HOT CHAI CORNER"
]

PHARMACY_MERCHANTS = [
    "APOLLO PHARMACY HEALTH", "MEDPLUS CHEMISTS & DRUGGISTS", "WELLNESS FOREVER PHARMACY",
    "JAN AUSHADHI KENDRA GENERIC", "SANOFI DISPENSARY MEDICAL", "LIFECARE PHARMACY STORE",
    "GUARDIAN PHARMACY RETAIL", "NOBLE CHEMISTS & DRUGGISTS", "METRO MEDICAL & SURGICAL",
    "ROYAL PHARMACY CHEMIST", "CITY HEALTH PHARMA MART", "SANJIVANI MEDICAL STORES"
]

CLINIC_DOCTOR_MERCHANTS = [
    "MAX HEALTHCARE GERIATRIC CLINIC", "APOLLO CLINIC CONSULTATION", "FORTIS HOSPITAL OPD DEPT",
    "MANIPAL HOSPITALS CLINIC", "NARAYANA HRUDAYALAYA OPD", "LOCAL FAMILY PHYSICIAN CLINIC",
    "CITY DIAGNOSTICS & PATHOLOGY", "DR LAL PATHLABS SAMPLE", "METROPOLIS HEALTHCARE LAB"
]

EDUCATION_MERCHANTS = [
    "DELHI PUBLIC SCHOOL DPS FEES", "ST XAVIERS HIGH SCHOOL TUITION", "DAV PUBLIC SCHOOL MONTHLY FEES",
    "KENDRIYA VIDYALAYA KV FEES", "ALLEN CAREER INSTITUTE KOTA", "FIITJEE COACHING CENTER FEES",
    "AAKASH INSTITUTE MEDICAL FEES", "OXFORD BOOK STORE & STATIONERY", "COLLEGE HOSTEL MESS CHARGES"
]

TRANSPORT_MERCHANTS = [
    "IGL CNG GAS FILLING STATION", "MGL CNG PUMP STATION", "IOCL AUTO PETROL PUMP", "BPCL AUTO LPG STATION",
    "HPCL FUEL RECHARGE POINT", "DELHI METRO SMART CARD TAP", "MUMBAI LOCAL UTS RAIL TICKET",
    "NMMT BUS PASS TICKET", "BMTC BANGALORE BUS PASS", "FASTAG RECHARGE NHAI TOLL", "TYRE PUNCTURE & OIL WORKSHOP"
]

EMPLOYER_ENTITIES = [
    "TATA CONSULTANCY SERVICES", "INFOSYS LIMITED PAYROLL", "WIPRO TECHNOLOGIES SALARY",
    "HCL TECHNOLOGIES DIRECT", "TECH MAHINDRA CORP SALARY", "STATE GOVT TREASURY DDO",
    "MUNICIPAL CORP HEALTH DEPT", "CENTRAL PENSION CPAO DISBURSAL", "DELHI POLICE WELFARE DEPT",
    "RAILWAY ACCOUNTS DEPT PAYROLL", "PUBLIC WORKS DEPT SALARY"
]

UTILITY_MERCHANTS = [
    "TATA POWER MUMBAI ELECTRICITY", "BSES RAJDHANI POWER LTD", "MSEDCL LIGHT BILL PAYMENT",
    "BESCOM BANGALORE ELECTRICITY", "TSSPDCL HYDERABAD POWER BILL", "ADANI ELECTRICITY BILL",
    "RELIANCE JIO FIBER RECHARGE", "BHARTI AIRTEL POSTPAID BILL", "VODAFONE IDEA VI BILLDESK",
    "INDRAPRASTHA GAS PNG BILL", "MAHANAGAR GAS LIMITED MGL", "HP GAS LPG CYLINDER BOOKING",
    "INDANE GAS CYLINDER REFILL", "BHARAT GAS LPG AGRO SERVICE"
]

LENDER_ENTITIES = [
    "SBI HOME LOAN AUTO-DEBIT", "HDFC BANK MORTGAGE EMI", "ICICI HOME FINANCE LOAN",
    "BAJAJ FINANCE CONSUMER EMI", "CHOLAMANDALAM VEHICLE LOAN", "MUTHOOT FINANCE GOLD LOAN",
    "MANAPPURAM GOLD LOAN DUES", "SHRIRAM FINANCE TRUCK LOAN", "TVS CREDIT SERVICES EMI",
    "KCC CROP LOAN INTEREST PAYMENT"
]

# --- NARRATION GENERATOR HELPERS ---
def gen_upi_desc(merchant: str, city: str, ref_id: str, direction: str = "DR") -> str:
    handle = random.choice(["okhdfcbank", "oksbi", "paytm", "apl", "ybl", "axl", "barodampay", "icici"])
    m_slug = merchant.replace(" ", "")[:12].lower()
    style = random.randint(1, 6)
    if style == 1:
        return f"UPI/{direction}/{ref_id}/{merchant}/{handle}"
    elif style == 2:
        return f"UPI-P2M-{m_slug}-{city}-{ref_id[:4]}"
    elif style == 3:
        return f"PAYTM* {merchant} {city}"
    elif style == 4:
        return f"BHARATPE QR PAYMENT TO {merchant}"
    elif style == 5:
        return f"PHONEPE* {merchant} {city}"
    else:
        return f"GOOGLEPAY/{merchant}/{city}"

def gen_pos_desc(merchant: str, city: str, auth_code: str) -> str:
    style = random.randint(1, 4)
    if style == 1:
        return f"POS {auth_code} {merchant} {city} IN"
    elif style == 2:
        return f"POS DEBIT {merchant} STORE #{auth_code[:4]}"
    elif style == 3:
        return f"POS PURCHASE {merchant} - {city}"
    else:
        return f"VISA/MASTERCARD SWIPE AT {merchant}"

def gen_neft_desc(merchant: str, city: str, ref_id: str, is_cr: bool = False) -> str:
    bank_code = random.choice(["PUNB", "SBIN", "HDFC", "ICIC", "BARB", "UBIN", "CNRB", "KKBK"])
    ifsc = f"{bank_code}0{random.randint(100000, 999999)}"
    dir_str = "CR" if is_cr else "DR"
    style = random.randint(1, 3)
    if style == 1:
        return f"NEFT {dir_str}-{ifsc}-{merchant}-{city}"
    elif style == 2:
        return f"NEFT/{dir_str} TO {merchant} A/C {ref_id[:8]}"
    else:
        return f"INB/NEFT/{merchant}/{ref_id[:6]}"

def gen_imps_desc(merchant: str, city: str, rrn: str) -> str:
    style = random.randint(1, 3)
    bank_code = random.choice(["SBIN", "HDFC", "ICIC", "YESB", "AXIS"])
    if style == 1:
        return f"IMPS/{rrn}/{merchant}/{bank_code}/{city}"
    elif style == 2:
        return f"IMPS-P2A-{rrn}-{merchant}"
    else:
        return f"MOB/IMPS/{rrn[:6]}/{merchant}"

def gen_cash_desc(merchant: str, city: str, purpose: str) -> str:
    style = random.randint(1, 4)
    if style == 1:
        return f"CASH PAID FOR {purpose} TO {merchant} {city}"
    elif style == 2:
        return f"CASH PURCHASE AT {merchant} {city}"
    elif style == 3:
        return f"CASH PAYMENT TO {merchant} - {purpose}"
    else:
        return f"CASH COUNTER PAYMENT {merchant}"

def generate_persona_dataset(target_count: int = 53445, seed: int = 42) -> List[Dict[str, Any]]:
    random.seed(seed)
    records = []
    seen_descriptions = set()
    base_date = date(2025, 1, 1)

    # 9 Distinct Socio-Economic Personas with individual demographic traits
    persona_configs = [
        {"prefix": "farmer", "occ": "Farmer & Agricultural Cultivator", "house": "Rural Joint Family (6 members)", "inc": "Seasonal Agricultural Income", "country": "IN", "currency": "INR", "balance": 85000.0, "weight": 0.12},
        {"prefix": "daily_wage", "occ": "Construction Worker & Daily Laborer", "house": "Migrant Worker supporting rural family", "inc": "Low / Daily Cash Wages", "country": "IN", "currency": "INR", "balance": 4500.0, "weight": 0.12},
        {"prefix": "shop_owner", "occ": "Kirana Store & Grocery Shop Owner", "house": "Urban Semi-commercial Household", "inc": "Lower-Middle / Daily Variable Business Revenue", "country": "IN", "currency": "INR", "balance": 38000.0, "weight": 0.12},
        {"prefix": "driver", "occ": "Auto-Rickshaw & Cab Driver", "house": "Nuclear Family (4 members)", "inc": "Lower-Middle / Daily Commission", "country": "IN", "currency": "INR", "balance": 12000.0, "weight": 0.10},
        {"prefix": "public_servant", "occ": "Government High School Teacher / Staff Nurse", "house": "Dual-earner Middle-class Household", "inc": "Stable Middle Income", "country": "IN", "currency": "INR", "balance": 64000.0, "weight": 0.12},
        {"prefix": "student", "occ": "University Student", "house": "Single / Hostel Roommate", "inc": "Dependent on Family Allowance", "country": "IN", "currency": "INR", "balance": 3200.0, "weight": 0.10},
        {"prefix": "pensioner", "occ": "Retired Public Sector Pensioner", "house": "Elderly Couple", "inc": "Fixed Pension & Interest", "country": "IN", "currency": "INR", "balance": 92000.0, "weight": 0.10},
        {"prefix": "stressed", "occ": "Unstable Employment / Contract Worker", "house": "Single Earner with Multiple Dependents", "inc": "Under Financial Strain", "country": "IN", "currency": "INR", "balance": 850.0, "weight": 0.11},
        {"prefix": "wealthy", "occ": "Managing Director & Angel Investor", "house": "High-Net-Worth Household", "inc": "High Wealth", "country": "GLOBAL", "currency": "USD", "balance": 480000.0, "weight": 0.11}
    ]

    # Instantiate 1,200 unique individuals
    individuals = []
    for cfg in persona_configs:
        n_ind = int(1200 * cfg["weight"])
        for i in range(1, n_ind + 1):
            city = random.choice(INDIAN_CITIES if cfg["country"] == "IN" else US_GLOBAL_CITIES)
            individuals.append({
                "user_id": f"usr_{cfg['prefix']}_{i:03d}",
                "config": cfg,
                "city": city,
                "current_date": base_date + timedelta(days=random.randint(0, 15)),
                "running_balance": cfg["balance"]
            })

    agri_domains = list(AGRI_CATALOG.keys())

    while len(records) < target_count:
        ind = random.choice(individuals)
        cfg = ind["config"]
        p_type = cfg["prefix"]
        city = ind["city"]
        
        # Advance individual date realistically
        ind["current_date"] += timedelta(days=random.randint(1, 4))
        if ind["current_date"] > date(2026, 11, 20):
            ind["current_date"] = base_date + timedelta(days=random.randint(0, 30))

        ref = f"{random.randint(10000000, 99999999)}"
        is_trsf = False
        is_rec = False

        if p_type == "farmer":
            scenario_choice = random.choice(["agri_exp", "crop_sale", "rural_exp", "kcc_loan"])
            if scenario_choice == "agri_exp":
                dom = random.choice(agri_domains)
                merchant = random.choice(AGRI_CATALOG[dom])
                cat = "Agriculture"
                subcat = f"{dom} & Supplies"
                typ = "expense"
                is_inc = False
                amt = round(random.uniform(500, 18500), 2)
                if dom in ("Agricultural Labor",):
                    rail = "CASH"
                    desc = gen_cash_desc(merchant, city, dom)
                elif dom in ("Equipment Repair & Spares", "Tractor & Diesel", "Fertilizers", "Seeds"):
                    rail = random.choice(["POS", "UPI", "CASH"])
                    desc = gen_upi_desc(merchant, city, ref) if rail == "UPI" else (gen_pos_desc(merchant, city, ref) if rail == "POS" else gen_cash_desc(merchant, city, dom))
                elif dom in ("Irrigation", "Warehousing", "Transport"):
                    rail = random.choice(["NEFT", "IMPS", "UPI"])
                    desc = gen_neft_desc(merchant, city, ref) if rail == "NEFT" else (gen_imps_desc(merchant, city, ref) if rail == "IMPS" else gen_upi_desc(merchant, city, ref))
                else:
                    rail = random.choice(["UPI", "POS", "NEFT"])
                    desc = gen_upi_desc(merchant, city, ref) if rail == "UPI" else gen_pos_desc(merchant, city, ref)
            elif scenario_choice == "crop_sale":
                mandi = random.choice(AGRI_CATALOG["Produce Markets & APMC Mandis"])
                merchant = mandi
                cat = "Income"
                subcat = "Agricultural Crop Sales"
                typ = "income"
                is_inc = True
                rail = random.choice(["NEFT", "IMPS", "CASH"])
                amt = round(random.uniform(25000, 180000), 2)
                desc = gen_neft_desc(mandi, city, ref, is_cr=True) if rail == "NEFT" else (f"IMPS/CR/{ref}/{mandi}/{city}" if rail == "IMPS" else f"CASH SALE LOT PRODUCE AT {mandi} {city}")
            elif scenario_choice == "kcc_loan":
                merchant = "KCC CROP LOAN INTEREST PAYMENT"
                cat = "Financial Services"
                subcat = "Loan Interest & Principal"
                typ = "expense"
                is_inc = False
                rail = "NEFT"
                amt = round(random.uniform(3500, 16000), 2)
                desc = f"NEFT DR TO {merchant} REF {ref[:6]}"
            else:
                kirana = random.choice(KIRANA_MERCHANTS)
                merchant = kirana
                cat = "Groceries"
                subcat = "Local Produce & Bakeries"
                typ = "expense"
                is_inc = False
                rail = random.choice(["UPI", "CASH"])
                amt = round(random.uniform(300, 3500), 2)
                desc = gen_upi_desc(kirana, city, ref) if rail == "UPI" else gen_cash_desc(kirana, city, "PROVISIONS")

        elif p_type == "daily_wage":
            sub_type = random.choice(["wage", "atm", "remit", "dhaba", "tea", "recharge", "rent", "med"])
            if sub_type == "wage":
                merchant = "SITE CONTRACTOR CASH WAGES"
                cat = "Income"
                subcat = "Daily Wages"
                typ = "income"
                is_inc = True
                rail = "CASH"
                amt = round(random.uniform(500, 1200), 2)
                desc = f"CASH WAGE RECEIVED FROM {merchant} {city}"
            elif sub_type == "atm":
                merchant = "SBI ATM CASH WITHDRAWAL"
                cat = "Financial Services"
                subcat = "ATM & Cash"
                typ = "expense"
                is_inc = False
                rail = "ATM"
                amt = round(float(random.choice([500, 1000, 1500, 2000, 2500, 3000])), 2)
                desc = f"ATM CASH WITHDRAWAL SBI ATM #{ref[:4]} {city}"
            elif sub_type == "remit":
                merchant = "FAMILY VILLAGE REMITTANCE"
                cat = "Financial Services"
                subcat = "Family Transfers"
                typ = "transfer"
                is_inc = False
                is_trsf = True
                rail = "IMPS"
                amt = round(random.uniform(2000, 8000), 2)
                desc = gen_imps_desc(merchant, city, ref)
            elif sub_type == "tea":
                merchant = random.choice(CANTEEN_TEA_MERCHANTS)
                cat = "Food & Dining"
                subcat = "Cafes & Coffee Shops"
                typ = "expense"
                is_inc = False
                rail = "UPI"
                amt = round(random.uniform(15, 60), 2)
                desc = gen_upi_desc(merchant, city, ref)
            elif sub_type == "recharge":
                merchant = "JIO PREPAID 28-DAY MOBILE RECHARGE"
                cat = "Utilities"
                subcat = "Mobile & Cellular"
                typ = "expense"
                is_inc = False
                is_rec = True
                rail = "UPI"
                amt = round(random.uniform(239, 299), 2)
                desc = f"BBPS/MOBILE/{merchant}/{city}"
            elif sub_type == "rent":
                merchant = "SHARED ROOM CASH RENT TO LANDLORD"
                cat = "Housing"
                subcat = "Rent"
                typ = "expense"
                is_inc = False
                is_rec = True
                rail = "CASH"
                amt = round(random.uniform(1800, 3400), 2)
                desc = f"CASH PAID FOR SHARED ROOM RENT {city}"
            else:
                merchant = random.choice(PHARMACY_MERCHANTS)
                cat = "Health & Fitness"
                subcat = "Pharmacy & Prescriptions"
                typ = "expense"
                is_inc = False
                rail = "CASH"
                amt = round(random.uniform(40, 280), 2)
                desc = gen_cash_desc(merchant, city, "MEDICINES")

        elif p_type == "shop_owner":
            sub_type = random.choice(["settle", "counter_cash", "wholesale", "rent", "power", "dairy"])
            if sub_type == "settle":
                merchant = "BHARATPE QR SETTLEMENT"
                cat = "Income"
                subcat = "Business Revenue"
                typ = "income"
                is_inc = True
                rail = "UPI"
                amt = round(random.uniform(3500, 18000), 2)
                desc = f"UPI/CR/{ref}/{merchant}/{city}"
            elif sub_type == "counter_cash":
                merchant = "COUNTER SALES CASH COLLECTIONS"
                cat = "Income"
                subcat = "Business Revenue"
                typ = "income"
                is_inc = True
                rail = "CASH"
                amt = round(random.uniform(2500, 9500), 2)
                desc = f"CASH COUNTER COLLECTION {city}"
            elif sub_type == "wholesale":
                merchant = "METRO CASH & CARRY WHOLESALE"
                cat = "Shopping"
                subcat = "Pantry & Wholesale"
                typ = "expense"
                is_inc = False
                rail = "NEFT"
                amt = round(random.uniform(12000, 48000), 2)
                desc = gen_neft_desc(merchant, city, ref)
            elif sub_type == "rent":
                merchant = "COMMERCIAL SHOP RENT TO LANDLORD"
                cat = "Housing"
                subcat = "Rent"
                typ = "expense"
                is_inc = False
                is_rec = True
                rail = "NEFT"
                amt = round(random.uniform(8500, 19500), 2)
                desc = f"NEFT DR FOR COMMERCIAL SHOP RENT {city}"
            else:
                merchant = random.choice(UTILITY_MERCHANTS)
                cat = "Utilities"
                subcat = "Electricity & Power"
                typ = "expense"
                is_inc = False
                is_rec = True
                rail = "UPI"
                amt = round(random.uniform(1500, 6500), 2)
                desc = gen_upi_desc(merchant, city, ref)

        elif p_type == "driver":
            sub_type = random.choice(["cng", "payout", "loan", "toll", "service"])
            if sub_type == "cng":
                merchant = random.choice(TRANSPORT_MERCHANTS)
                cat = "Transportation"
                subcat = "Fuel & Gas Stations"
                typ = "expense"
                is_inc = False
                rail = random.choice(["UPI", "POS"])
                amt = round(random.uniform(250, 850), 2)
                desc = gen_upi_desc(merchant, city, ref) if rail == "UPI" else gen_pos_desc(merchant, city, ref)
            elif sub_type == "payout":
                merchant = random.choice(["UBER INDIA DRIVER PAYOUT", "OLA CABS WEEKLY EARNINGS", "RAPIDO CAPTAIN PAYOUT"])
                cat = "Income"
                subcat = "Freelance & Consulting"
                typ = "income"
                is_inc = True
                rail = "IMPS"
                amt = round(random.uniform(1200, 5500), 2)
                desc = f"IMPS/CR/{ref}/{merchant}/{city}"
            elif sub_type == "loan":
                merchant = "CHOLAMANDALAM VEHICLE LOAN"
                cat = "Financial Services"
                subcat = "Loan Interest & Principal"
                typ = "expense"
                is_inc = False
                is_rec = True
                rail = "NEFT"
                amt = round(random.uniform(4500, 7800), 2)
                desc = f"NACH/DR/{ref[:6]}/{merchant}/{city}"
            elif sub_type == "toll":
                merchant = "FASTAG RECHARGE NHAI TOLL"
                cat = "Transportation"
                subcat = "Tolls & Parking"
                typ = "expense"
                is_inc = False
                rail = "UPI"
                amt = round(random.uniform(300, 1000), 2)
                desc = f"BBPS/FASTAG/{merchant}/{city}"
            else:
                merchant = "TYRE PUNCTURE & VEHICLE SERVICE"
                cat = "Transportation"
                subcat = "Vehicle Maintenance & Service"
                typ = "expense"
                is_inc = False
                rail = "CASH"
                amt = round(random.uniform(150, 950), 2)
                desc = f"CASH PAID FOR TYRE PUNCTURE REPAIR {city}"

        elif p_type == "public_servant":
            sub_type = random.choice(["salary", "home_loan", "insurance", "pension_fund", "grocery", "pharma"])
            if sub_type == "salary":
                employer = random.choice(EMPLOYER_ENTITIES)
                merchant = employer
                cat = "Income"
                subcat = "Salary & Wages"
                typ = "income"
                is_inc = True
                is_rec = True
                rail = "NEFT"
                amt = round(random.uniform(48000, 88000), 2)
                desc = f"CMS/CR/{employer}/SALARY {city}"
            elif sub_type == "home_loan":
                merchant = random.choice(LENDER_ENTITIES)
                cat = "Housing"
                subcat = "Mortgage"
                typ = "expense"
                is_inc = False
                is_rec = True
                rail = "NEFT"
                amt = round(random.uniform(18000, 32000), 2)
                desc = f"ACH DR {merchant} MANDATE {ref[:5]}"
            elif sub_type == "insurance":
                merchant = "LIC OF INDIA JEEVAN ANAND"
                cat = "Health & Fitness"
                subcat = "Health & Life Insurance"
                typ = "expense"
                is_inc = False
                is_rec = True
                rail = "NEFT"
                amt = round(random.uniform(3200, 7500), 2)
                desc = f"ECS DR TO {merchant} PREMIUM"
            elif sub_type == "grocery":
                merchant = "RELIANCE SMART BAZAAR SUPERMARKET"
                cat = "Groceries"
                subcat = "Supermarkets"
                typ = "expense"
                is_inc = False
                rail = "POS"
                amt = round(random.uniform(3200, 8500), 2)
                desc = gen_pos_desc(merchant, city, ref)
            else:
                merchant = random.choice(PHARMACY_MERCHANTS)
                cat = "Health & Fitness"
                subcat = "Pharmacy & Prescriptions"
                typ = "expense"
                is_inc = False
                rail = "POS"
                amt = round(random.uniform(1200, 3800), 2)
                desc = gen_pos_desc(merchant, city, ref)

        elif p_type == "student":
            sub_type = random.choice(["pocket_money", "mess", "books", "metro", "canteen", "sub"])
            if sub_type == "pocket_money":
                merchant = "FAMILY ALLOWANCE TRANSFER"
                cat = "Income"
                subcat = "Other Income"
                typ = "income"
                is_inc = True
                rail = "UPI"
                amt = round(random.uniform(4000, 10000), 2)
                desc = f"UPI/CR/{ref}/FATHER ALLOWANCE/okhdfc"
            elif sub_type == "mess":
                merchant = "COLLEGE HOSTEL MESS CHARGES"
                cat = "Food & Dining"
                subcat = "Cafes & Coffee Shops"
                typ = "expense"
                is_inc = False
                is_rec = True
                rail = "UPI"
                amt = round(random.uniform(3200, 4800), 2)
                desc = f"UPI/DR/{ref}/{merchant}/{city}"
            elif sub_type == "books":
                merchant = random.choice(EDUCATION_MERCHANTS)
                cat = "Education"
                subcat = "Books & Materials"
                typ = "expense"
                is_inc = False
                rail = "UPI"
                amt = round(random.uniform(250, 1500), 2)
                desc = gen_upi_desc(merchant, city, ref)
            elif sub_type == "metro":
                merchant = "DELHI METRO SMART CARD RECHARGE"
                cat = "Transportation"
                subcat = "Public Transit & Metro"
                typ = "expense"
                is_inc = False
                rail = "UPI"
                amt = round(random.uniform(100, 500), 2)
                desc = gen_upi_desc(merchant, city, ref)
            elif sub_type == "sub":
                merchant = "SPOTIFY STUDENT SUBSCRIPTION"
                cat = "Software & Subscriptions"
                subcat = "Streaming Media & Audio"
                typ = "expense"
                is_inc = False
                is_rec = True
                rail = "CARD"
                amt = 59.0
                desc = f"POS {ref[:6]} {merchant} INTERNET"
            else:
                merchant = random.choice(CANTEEN_TEA_MERCHANTS)
                cat = "Food & Dining"
                subcat = "Fast Food"
                typ = "expense"
                is_inc = False
                rail = "UPI"
                amt = round(random.uniform(25, 120), 2)
                desc = f"chai nashta at {merchant.lower()} {city.lower()}"

        elif p_type == "pensioner":
            sub_type = random.choice(["pension", "fd_interest", "doctor", "pharma", "mediclaim", "gift"])
            if sub_type == "pension":
                merchant = "CENTRAL PENSION ACCOUNTING OFFICE CPAO"
                cat = "Income"
                subcat = "Government & Benefits"
                typ = "income"
                is_inc = True
                is_rec = True
                rail = "NEFT"
                amt = round(random.uniform(32000, 58000), 2)
                desc = f"NEFT-CR-CPAO GOVT PENSION DISBURSAL {ref[:6]}"
            elif sub_type == "fd_interest":
                merchant = "SBI FIXED DEPOSIT INTEREST CREDIT"
                cat = "Income"
                subcat = "Interest Income"
                typ = "income"
                is_inc = True
                rail = "NEFT"
                amt = round(random.uniform(7500, 22000), 2)
                desc = f"NEFT CR FOR SBI FIXED DEPOSIT QUARTERLY INTEREST"
            elif sub_type == "doctor":
                merchant = random.choice(CLINIC_DOCTOR_MERCHANTS)
                cat = "Health & Fitness"
                subcat = "Doctor & Medical Visits"
                typ = "expense"
                is_inc = False
                rail = "POS"
                amt = round(random.uniform(800, 2500), 2)
                desc = gen_pos_desc(merchant, city, ref)
            elif sub_type == "mediclaim":
                merchant = "NEW INDIA ASSURANCE SENIOR MEDICLAIM"
                cat = "Health & Fitness"
                subcat = "Health & Life Insurance"
                typ = "expense"
                is_inc = False
                is_rec = True
                rail = "NEFT"
                amt = round(random.uniform(18000, 34000), 2)
                desc = f"NEFT DR TO {merchant} ANNUAL PREMIUM"
            elif sub_type == "gift":
                merchant = "FAMILY GIFT TRANSFER TO GRANDCHILDREN"
                cat = "Financial Services"
                subcat = "Family Transfers"
                typ = "transfer"
                is_inc = False
                is_trsf = True
                rail = "NEFT"
                amt = round(random.uniform(2000, 5000), 2)
                desc = f"NEFT DR FOR BIRTHDAY GIFT TO GRANDCHILDREN"
            else:
                merchant = random.choice(PHARMACY_MERCHANTS)
                cat = "Health & Fitness"
                subcat = "Pharmacy & Prescriptions"
                typ = "expense"
                is_inc = False
                rail = "UPI"
                amt = round(random.uniform(1500, 4200), 2)
                desc = gen_upi_desc(merchant, city, ref)

        elif p_type == "stressed":
            sub_type = random.choice(["contract_wage", "gold_loan", "overdue_bill", "fee_penalty", "clinic", "hand_loan"])
            if sub_type == "contract_wage":
                merchant = "INFORMAL CONTRACT LABOUR CASH"
                cat = "Income"
                subcat = "Freelance & Consulting"
                typ = "income"
                is_inc = True
                rail = "CASH"
                amt = round(random.uniform(800, 2800), 2)
                desc = f"CASH PAID FOR DAILY LABOUR WAGE {city}"
            elif sub_type == "gold_loan":
                merchant = "MANAPPURAM GOLD LOAN INTEREST"
                cat = "Financial Services"
                subcat = "Loan Interest & Principal"
                typ = "expense"
                is_inc = False
                rail = "UPI"
                amt = round(random.uniform(650, 1850), 2)
                desc = gen_upi_desc(merchant, city, ref)
            elif sub_type == "overdue_bill":
                merchant = "ELECTRICITY DISCONNECT OVERDUE PENALTY"
                cat = "Utilities"
                subcat = "Electricity & Power"
                typ = "expense"
                is_inc = False
                rail = "UPI"
                amt = round(random.uniform(350, 1200), 2)
                desc = f"BBPS/PENALTY/{merchant}/{city}"
            elif sub_type == "fee_penalty":
                merchant = "BANK MINIMUM BALANCE PENALTY"
                cat = "Financial Services"
                subcat = "Bank Fees & Charges"
                typ = "expense"
                is_inc = False
                rail = "DIRECT"
                amt = round(random.uniform(177, 354), 2)
                desc = f"DIRECT DR BANK MIN BAL PENALTY CHG + GST"
            elif sub_type == "hand_loan":
                merchant = "HAND LOAN CASH BORROWED FROM RELATIVE"
                cat = "Income"
                subcat = "Other Income"
                typ = "income"
                is_inc = True
                rail = "CASH"
                amt = round(random.uniform(2000, 8000), 2)
                desc = f"CASH HAND LOAN BORROWED FROM RELATIVE {city}"
            else:
                merchant = "EMERGENCY CLINIC TREATMENT"
                cat = "Health & Fitness"
                subcat = "Doctor & Medical Visits"
                typ = "expense"
                is_inc = False
                rail = "CASH"
                amt = round(random.uniform(450, 1800), 2)
                desc = f"CASH PAYMENT TO EMERGENCY CLINIC {city}"

        else: # wealthy
            sub_type = random.choice(["dividend", "real_estate_rent", "advisory", "resort", "club", "luxury_retail"])
            u_city = random.choice(US_GLOBAL_CITIES)
            if sub_type == "dividend":
                merchant = "VENTURE DIVIDENDS & EQUITY DISTRIBUTION"
                cat = "Income"
                subcat = "Investments & Dividends"
                typ = "income"
                is_inc = True
                rail = "DIRECT"
                amt = round(random.uniform(15000, 85000), 2)
                desc = f"WIRE CR-VENTURE DIVIDENDS & EQUITY DISTRIBUTION {ref[:6]}"
            elif sub_type == "real_estate_rent":
                merchant = "COMMERCIAL REAL ESTATE LEASE RENT"
                cat = "Income"
                subcat = "Rental Income"
                typ = "income"
                is_inc = True
                is_rec = True
                rail = "ACH"
                amt = round(random.uniform(12000, 35000), 2)
                desc = f"ACH CR-COMMERCIAL REAL ESTATE LEASE RENT {u_city}"
            elif sub_type == "advisory":
                merchant = "MORGAN STANLEY WEALTH MANAGEMENT"
                cat = "Financial Services"
                subcat = "Brokerage & Advisory"
                typ = "expense"
                is_inc = False
                is_rec = True
                rail = "DIRECT"
                amt = round(random.uniform(2500, 8500), 2)
                desc = f"DIRECT DEBIT {merchant} ADVISORY FEE {u_city}"
            elif sub_type == "resort":
                merchant = "FOUR SEASONS RESORT & LUXURY HOTEL"
                cat = "Lifestyle & Entertainment"
                subcat = "Hotels & Lodging"
                typ = "expense"
                is_inc = False
                rail = "CARD"
                amt = round(random.uniform(2800, 12500), 2)
                desc = f"POS {ref[:6]} {merchant} {u_city} CARD"
            elif sub_type == "club":
                merchant = "BERKELEY COUNTRY CLUB MEMBERSHIP DUES"
                cat = "Lifestyle & Entertainment"
                subcat = "Hobbies & Recreation"
                typ = "expense"
                is_inc = False
                is_rec = True
                rail = "ACH"
                amt = round(random.uniform(4500, 12000), 2)
                desc = f"ACH DR FOR {merchant} DUES"
            else:
                merchant = "SOTHEBYS CONTEMPORARY ART & AUCTIONS"
                cat = "Shopping"
                subcat = "Personal Accessories"
                typ = "expense"
                is_inc = False
                rail = "DIRECT"
                amt = round(random.uniform(4500, 32000), 2)
                desc = f"WIRE DR TO {merchant} {u_city}"

        if desc in seen_descriptions:
            continue
        seen_descriptions.add(desc)

        # Running balance adjustment
        if is_inc:
            ind["running_balance"] += amt
        else:
            ind["running_balance"] -= amt

        records.append({
            "transaction_id": f"finora_syn_{len(records)+1:07d}",
            "synthetic_user_id": ind["user_id"],
            "description": desc,
            "normalized_description": desc.strip().lower(),
            "merchant_name": merchant,
            "merchant_id": f"m_{abs(hash(merchant)) % 100000:05d}",
            "category": cat,
            "subcategory": subcat,
            "transaction_type": typ,
            "amount": amt,
            "currency": cfg["currency"],
            "payment_rail": rail,
            "country": cfg["country"],
            "transaction_date": ind["current_date"].isoformat(),
            "is_income": is_inc,
            "is_recurring": is_rec,
            "is_transfer": is_trsf,
            "is_refund": False,
            "is_fraud": False,
            "source_dataset": "finora_persona_engine",
            "source_record_id": f"gen_{len(records)+1}",
            "data_origin": "FINORA_SYNTHETIC",
            "label_confidence": 1.0,
            "data_quality": "high",
            "demographic_occupation": cfg["occ"],
            "demographic_household": cfg["house"],
            "demographic_income_level": cfg["inc"]
        })

    return records
