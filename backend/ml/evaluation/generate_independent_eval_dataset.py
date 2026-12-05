"""
Independent Transaction Intelligence Benchmark Dataset Generator.

Generates a realistic, highly challenging independent evaluation dataset of Indian
financial transaction narrations across 14 canonical categories.
Features:
- Completely separate and non-overlapping with FINORA training/val/test splits.
- Real-world Indian payment rails: UPI, NEFT, IMPS, POS/Debit, ATM, NACH/AutoDebit, Payment Gateways.
- Realistic banking abbreviations, noise tokens, terminal IDs, and UTR codes.
- Authentic scenarios: unfamiliar local merchants, ambiguous narrations, transfers,
  salary/income, refunds, reversals, recurring mandates, and utility billers.
- Independent ground truth assignment based on objective financial accounting principles.
- Zero obvious category keywords on challenging subsets to test genuine semantic understanding.
"""

import json
import random
import re
from pathlib import Path
from typing import Dict, List, Any
import pandas as pd
import pyarrow.parquet as pq

# Canonical 14 categories
TAXONOMY_CATEGORIES = [
    "Agriculture",
    "Education",
    "Financial Services",
    "Food & Dining",
    "Groceries",
    "Health & Fitness",
    "Housing",
    "Income",
    "Lifestyle & Entertainment",
    "Shopping",
    "Software & Subscriptions",
    "Transportation",
    "Uncategorized",
    "Utilities"
]

OUTPUT_DIR = Path("backend/ml/evaluation/datasets")
MIRROR_DIR = Path(r"D:\FINORA_DATA\evaluation")
EXISTING_SPLITS_DIR = Path(r"D:\FINORA_DATA\processed\splits")


def build_evaluation_pool() -> List[Dict[str, Any]]:
    """Build the comprehensive, curated list of independent benchmark records."""
    random.seed(42)
    records: List[Dict[str, Any]] = []

    # 1. AGRICULTURE (85 items)
    agri_merchants = [
        ("Kaveri Seed Co Ltd", "Seeds & Hybrids", "UPI/KAVERI SEEDS/9812903120/okhdfc", "UPI"),
        ("Iffco E-Bazar Kendra", "Fertilizer Retail", "POS 481920 IFFCO BAZAR INDORE MP", "POS"),
        ("Coromandel International", "Agro Chemicals", "NEFT-N3201928491-COROMANDEL INT-CORP0001", "NEFT"),
        ("Anand Milk Union Amul Depot", "Dairy Inputs", "IMPS/P2A/4819203810/AMUL DAIRY KENDRA/SBI", "IMPS"),
        ("Jai Kisan Krishi Seva", "Fertilizers & Seeds", "UPI/9849102839/JAI KISAN SEVA/paytm", "UPI"),
        ("Mahyco Hybrid Seeds", "Seeds Wholesale", "POS DEBIT MAHYCO SEED DISTRIBUTOR JALNA", "POS"),
        ("Nuziveedu Seeds Ltd", "Cotton & Field Seeds", "NEFT-NZVDSEEDS8192-NUZIVEEDU SEEDS-HDFC", "NEFT"),
        ("Chambal Fertilisers Chem", "Urea & Plant Nutrients", "RTGS-CHAMBALFERT-CORP-91823741", "NEFT"),
        ("Rallis India Crop Protection", "Pesticides", "UPI/RALLIS IND CROP/icici", "UPI"),
        ("Bayer CropScience Kendra", "Agrochemicals", "POS 81920 BAYER CROPSCIENCE DEPO PUNJAB", "POS"),
        ("Dhanuka Agritech Outlet", "Herbicides", "UPI/DHANUKA AGRI/paytm", "UPI"),
        ("Kubota Agricultural Spares", "Tractor Equipment", "IMPS/6192837410/KUBOTA SPARES PUNJAB/PNB", "IMPS"),
        ("Mahindra Krishi Mitra", "Farm Implements", "POS 91823 M&M TRACTOR SPARES NASHIK", "POS"),
        ("Sonalika Tractors Spares", "Tractor Parts", "NEFT-SONALIKA TRAC SERVICE-HDFC000004", "NEFT"),
        ("Jain Irrigation Systems", "Drip Irrigation", "RTGS-JAINIRRIG SYS-91820391-SBI", "NEFT"),
        ("Netafim India Drip Kit", "Micro Irrigation", "UPI/NETAFIM INDIA/axisbank", "UPI"),
        ("Krishi Vigyan Kendra Mandi", "Soil Testing & Seeds", "POS 10928 KVK SOIL TESTING CELL BARAMATI", "POS"),
        ("Azadpur Mandi Grain Lot", "Grain Mandi Auction", "NEFT-AZADPUR GRAIN COMMISS-PNB00019", "NEFT"),
        ("Vashi APMC Onion Potato Sec", "Wholesale Produce", "IMPS/8192038192/VASHI APMC COMMISS/MAHB", "IMPS"),
        ("Kisan Mandi Yard Unjha", "Spices Mandi Auction", "RTGS-UNJHA APMC YARD SPICES-BOB", "NEFT"),
        ("Godrej Agrovet Animal Feed", "Cattle Feed", "POS 8192 GAGROVET POULTRY FEED CHENNAI", "POS"),
        ("Suguna Foods Poultry Supplies", "Poultry Feeds", "UPI/SUGUNA FEEDS/sbi", "UPI"),
        ("Venky's Breeder & Feed", "Hatchery Supplies", "NEFT-VENKYS POULTRY FEEDS PUNE-ICICI", "NEFT"),
        ("National Seeds Corporation", "Certified Seeds", "POS NSC GOVT SEED KENDRA LUCKNOW", "POS"),
        ("IFFCO Kisan Sanchar Green", "Agri Telephony & Spares", "UPI/IFFCO KISAN GREEN/airtel", "UPI"),
        ("Pashu Aahar Kendra Karnal", "Livestock Fodder", "POS 8491 PASHU AAHAR DISTRIB HARYANA", "POS"),
        ("Kisan Agri Drones Sprayers", "Drone Spraying Service", "UPI/AGRIDRONE SPRAY/paytm", "UPI"),
        ("Shree Ram Krishi Kendra", "Farm Supplies", "UPI/SHREE RAM KRISHI/barodampay", "UPI"),
        ("Bharat Krishi Yantra Udyog", "Plows & Cultivators", "IMPS/81920381/BHARAT KRISHI YANTRA/BOI", "IMPS"),
        ("Pioneer Hi-Bred Seeds", "Maize Seeds", "NEFT-PIONEER SEEDS INDIA-CITI000001", "NEFT"),
    ]
    for m_name, sub, narr_base, rail in agri_merchants:
        for suffix in ["", " REF #9182", " TXN-4819", " BLR"]:
            records.append({
                "description": f"{narr_base}{suffix}".strip(),
                "raw_merchant": m_name,
                "category": "Agriculture",
                "subcategory": sub,
                "transaction_type": "expense",
                "rail": rail,
                "scenario_tag": "unfamiliar_merchant",
                "ground_truth_rationale": "Purchase of agricultural inputs, farm equipment, fertilizer, seeds, or mandi wholesale trading.",
                "has_explicit_category_keyword": False
            })
            if len([r for r in records if r["category"] == "Agriculture"]) >= 85:
                break

    # 2. EDUCATION (85 items)
    edu_merchants = [
        ("Allen Career Institute Kota", "Competitive Coaching", "UPI/ALLEN CAREER INST/icici", "UPI"),
        ("FIITJEE Ltd Coaching", "Entrance Prep", "POS 981290 FIITJEE SOUTH DELHI", "POS"),
        ("Aakash Educational Services", "Medical Entrance Prep", "NEFT-AAKASH EDUCATIONAL SVC-HDFC000001", "NEFT"),
        ("Resonance Eduventures", "IIT-JEE Prep", "UPI/RESONANCE EDU/paytm", "UPI"),
        ("Bits Pilani Exam Cell", "University Fees", "NEFT-BITS PILANI EXAM FEE-SBIN0001", "NEFT"),
        ("Delhi University Exam Dean", "Semester Exam Fee", "PAYU*DELHI UNIV EXAM DEAN DEL", "GATEWAY"),
        ("IIT Madras Academic Fee", "Tuition Fee", "RTGS-IIT MADRAS ACADEMIC-SBI0004", "NEFT"),
        ("Vellore Institute of Tech", "Tuition & Lab Fee", "BILLDESK*VIT VELLORE TUITION FEE", "GATEWAY"),
        ("Manipal Academy Higher Edu", "University Term Fee", "RAZORPAY*MAHE MANIPAL TERM FEE", "GATEWAY"),
        ("Oxford Book Depot Kolkata", "Academic Books", "POS 48192 OXFORD BOOK DEPOT PARK ST", "POS"),
        ("Higginbothams Bookstall", "Educational Textbooks", "POS HIGGINBOTHAMS MOUNT ROAD CHE", "POS"),
        ("Sapna Book House Bangalore", "Textbooks & Stationery", "UPI/SAPNA BOOK HOUSE/hdfcbank", "UPI"),
        ("Central Board of Sec Edu", "Board Verification", "BILLDESK*CBSE EXAM REG FEE DEL", "GATEWAY"),
        ("Unacademy Plus Subscription", "EdTech Learning", "PAYU*UNACADEMY SUBSCRIPTION BLR", "GATEWAY"),
        ("PhysicsWallah PW Live", "EdTech Video Prep", "UPI/PHYSICSWALLAH/razorpay", "UPI"),
        ("Adda247 Govt Job Prep", "Exam Prep Portal", "RAZORPAY*METIS EDU ADDA247 GGN", "GATEWAY"),
        ("Coursera Certification Fee", "Professional Cert", "PAYPAL *COURSERA CERT MOOC", "GATEWAY"),
        ("Udemy Online Tech Course", "Self-Paced Courses", "POS DEBIT UDEMY INDIA TECH CRSE", "POS"),
        ("British Council IELTS Exam", "Language Proficiency", "NEFT-BRITISH COUNCIL INDIA-HSBC001", "NEFT"),
        ("IDP Education IELTS Booking", "Study Abroad Exam", "BILLDESK*IDP EDUCATION IN DEL", "GATEWAY"),
        ("Kendriya Vidyalaya Fee Portal", "School Tuition", "UBI UBI*KV SANGATHAN FEE PORTAL", "GATEWAY"),
        ("Delhi Public School Society", "Quarterly School Fee", "NEFT-DPS NOIDA SEC 30 FEE-HDFC", "NEFT"),
        ("The Mother's International", "Primary School Tuition", "AUTODEBIT/MOTHERS INT SCH DEL", "NACH"),
        ("EuroKids Pre-School Fee", "Early Childhood Edu", "UPI/EUROKIDS PRE-SCHOOL/paytm", "UPI"),
        ("BYJU'S Learning App Tuition", "K-12 Tuition Program", "NACH/THINK AND LEARN BYJUS/9812", "NACH"),
    ]
    for m_name, sub, narr_base, rail in edu_merchants:
        for suffix in ["", " 2026-T1", " Q3 FEE", " REG-912"]:
            records.append({
                "description": f"{narr_base}{suffix}".strip(),
                "raw_merchant": m_name,
                "category": "Education",
                "subcategory": sub,
                "transaction_type": "expense",
                "rail": rail,
                "scenario_tag": "unfamiliar_merchant",
                "ground_truth_rationale": "Tuition, institutional examination fees, textbooks, EdTech, coaching, or certification expenses.",
                "has_explicit_category_keyword": any(k in narr_base.lower() for k in ["fee", "exam", "school", "edu", "book"])
            })
            if len([r for r in records if r["category"] == "Education"]) >= 85:
                break

    # 3. FINANCIAL SERVICES (110 items)
    fin_merchants = [
        ("HDFC Bank Credit Card Bill", "Credit Card Payment", "AUTODEBIT/HDFC BANK CC/541289XXXX", "NACH"),
        ("SBI Card Payment Desk", "Credit Card Settlement", "BILLDESK*SBICARD PAYMENT GGN", "GATEWAY"),
        ("ICICI Bank Home Loan EMI", "Loan Installment", "NACH/ICICI BANK HL EMI/LA481920", "NACH"),
        ("Bajaj Finance Consumer EMI", "Consumer Durable Loan", "AUTOPAY/BAJAJ FINANCE LTD/48192", "NACH"),
        ("HDFC Life Insurance Premium", "Life Insurance", "NACH/HDFC LIFE INS PREM/POL8192", "NACH"),
        ("ICICI Prudential Life Ins", "Term Insurance", "BILLDESK*ICICI PRUDENTIAL LIFE MUM", "GATEWAY"),
        ("Max Life Insurance Co", "Insurance Premium", "RAZORPAY*MAX LIFE INSURANCE", "GATEWAY"),
        ("Star Health Allied Insurance", "Health Insurance", "NEFT-STAR HEALTH ALLIED INS-HDFC01", "NEFT"),
        ("Zerodha Broking Limited", "Equity Brokerage & Funds", "UPI/ZERODHA BROKING/hdfcbank", "UPI"),
        ("Groww Nextbillion Technology", "Mutual Fund SIP Deposit", "AUTODEBIT/GROWW INVEST/BSE-STAR", "NACH"),
        ("Upstox RKSV Securities", "Stock Trading Margin", "UPI/UPSTOX SECURITIES/icici", "UPI"),
        ("Angel One Ltd Broking", "Demat AMC & Trading", "IMPS/98127391/ANGEL ONE BROKING/AXIS", "IMPS"),
        ("Nippon India Mutual Fund", "Equity MF SIP", "ACH DR-NIPPON INDIA MUTUAL FUND", "NACH"),
        ("SBI Mutual Fund Management", "Liquid Fund Purchase", "NEFT-SBI MUTUAL FUND INVEST-SBIN001", "NEFT"),
        ("Mirae Asset Investment", "Index Fund SIP", "ACH DR-MIRAE ASSET INVESTMENT IND", "NACH"),
        ("State Bank of India SMS Fee", "Bank Service Charges", "DEBIT: QUARTERLY SMS CHARGES SB A/C", "POS"),
        ("HDFC Bank Debit Card AMC", "Card Maintenance Charge", "DR: ANNUAL DEBIT CARD CHG + GST", "POS"),
        ("ICICI Bank ATM Withdrawal Fee", "Penal / ATM Overage Fee", "ATM SURCHARGE: 5TH CASH WDL NON-BASE", "ATM"),
        ("Axis Bank Cheque Return Fee", "Inward Return Penalty", "CONSOLIDATED CHQ RETURN PENALTY CHG", "POS"),
        ("CRED Club Card Settlement", "Card Repayment App", "UPI/CRED.CLUB/axisbank", "UPI"),
        ("Paytm Postpaid Monthly Bill", "BNPL Repayment", "RAZORPAY*ONEN97 PAYTM POSTPAID", "GATEWAY"),
        ("LazyPay PayU Finance", "Short Term Credit Pay", "PAYU*LAZYPAY CONSUMER CREDIT", "GATEWAY"),
        ("HDFC Securities Demat AMC", "Annual Maintenance Charge", "DR: DEMAT ANNUAL CHARGE DP ID 4819", "POS"),
        ("CAMS Mutual Fund Transfer", "RTA Transfer Fee", "ACH DR-CAMS REPO TRUST FUND DEPT", "NACH"),
        ("KFin Technologies Ltd", "Registrar Mutual Fund", "ACH DR-KFINTECH CORP SHARE TRUST", "NACH"),
        ("Tata Capital Housing Finance", "Home Loan Repayment", "NACH/TATA CAPITAL HOUSING/HL91823", "NACH"),
        ("Piramal Capital Housing", "Housing Loan Debit", "AUTODEBIT/PIRAMAL CAPITAL FIN/LN88", "NACH"),
        ("LIC of India Premium", "Life Insurance Policy", "ECS/LIC OF INDIA PREMIUM/POL381920", "NACH"),
    ]
    for m_name, sub, narr_base, rail in fin_merchants:
        for suffix in ["", " CHG", " INST-4", " TXN-091"]:
            records.append({
                "description": f"{narr_base}{suffix}".strip(),
                "raw_merchant": m_name,
                "category": "Financial Services",
                "subcategory": sub,
                "transaction_type": "expense",
                "rail": rail,
                "scenario_tag": "noisy_banking_code",
                "ground_truth_rationale": "Bank service fees, credit card repayments, insurance premiums, mutual fund SIPs, loan installments, or brokerage charges.",
                "has_explicit_category_keyword": any(k in narr_base.lower() for k in ["chg", "fee", "penalty", "card", "loan", "emi", "fund"])
            })
            if len([r for r in records if r["category"] == "Financial Services"]) >= 110:
                break

    # 4. FOOD & DINING (120 items)
    food_merchants = [
        ("Saravana Bhavan Chennai", "South Indian Dining", "POS 481920 SARAVANA BHAVAN T NAGAR", "POS"),
        ("Haldiram Snacks Gurgaon", "Sweets & Fast Food", "UPI/HALDIRAMS SEC 29/hdfcbank", "UPI"),
        ("Bikanervala Foods Delhi", "Vegetarian Restaurant", "POS BIKANERVALA FOODS CONNAUGHT DEL", "POS"),
        ("Swiggy Bundl Technologies", "Food Delivery App", "SWIGGY*ORDER7192019 BANGALORE", "GATEWAY"),
        ("Zomato Limited Gurgaon", "Online Restaurant Delivery", "ZOMATO*4819203810 GURGAON IN", "GATEWAY"),
        ("Chai Point Mountain Trail", "Tea & Snacks Cafe", "UPI/CHAI POINT/axisbank", "UPI"),
        ("Chaayos Sunshine Teahouse", "Tea Cafe Chain", "POS 91820 CHAAYOS CYBER CITY GGN", "POS"),
        ("The Belgian Waffle Co", "Desserts & Waffles", "UPI/BELGIAN WAFFLE CO/icici", "UPI"),
        ("Behrouz Biryani Cloud Kitchen", "Biryani Delivery", "RAZORPAY*REBEL FOODS BEHROUZ BLR", "GATEWAY"),
        ("Faasos Rebel Foods", "Quick Service Wraps", "UPI/FAASOS EATS/paytm", "UPI"),
        ("Karachi Bakery Hyderabad", "Bakery & Confectionery", "POS KARACHI BAKERY MOZZAM JAHI HYD", "POS"),
        ("Kayani Bakery Pune", "Traditional Bakery", "POS 38192 KAYANI BAKERY CAMP PUNE", "POS"),
        ("Nirula's Corner Delhi", "Ice Creams & Fast Food", "POS NIRULAS ICE CREAM SEC 18 NOIDA", "POS"),
        ("Barbeque Nation Hospitality", "Casual Buffet Dining", "POS 8192 BARBEQUE NATION KORAMANGALA", "POS"),
        ("Mainland China Speciality Rest", "Chinese Dining", "POS MAINLAND CHINA CHURCH ST BLR", "POS"),
        ("Paradise Biryani Secunderabad", "Hyderabadi Biryani", "UPI/PARADISE BIRYANI HYD/okhdfc", "UPI"),
        ("Bawarchi Restaurant RTC X Rd", "Traditional Biryani", "POS BAWARCHI RESTAURANT HYD IN", "POS"),
        ("Peter Cat Restaurant Park St", "Continental & Mughlai", "POS PETER CAT REST PARK ST KOLKATA", "POS"),
        ("Flurys Confectionery Kolkata", "Bakery & Tea Room", "POS FLURYS TEAROOM PARK ST KOL", "POS"),
        ("Vidyarthi Bhavan Gandhi Bazaar", "Traditional Dosa Eatery", "UPI/VIDYARTHI BHAVAN/sbi", "UPI"),
        ("MTR Mavalli Tiffin Room", "Heritage South Indian", "POS MTR LALBAGH ROAD BANGALORE", "POS"),
        ("Shiv Sagar Veg Restaurant", "Fast Food & Pav Bhaji", "POS SHIV SAGAR JUHU BEACH MUMBAI", "POS"),
        ("Gokul Refreshments Colaba", "Late Night Eatery", "POS GOKUL RESTAURANT COLABA MUM", "POS"),
        ("Leopold Cafe & Bar Colaba", "Heritage Cafe & Bar", "POS LEOPOLD CAFE MUMBAI 400001", "POS"),
        ("Keventers Milkshakes Depot", "Dairy Beverages", "UPI/KEVENTERS SHAKES/paytm", "UPI"),
        ("Mad Over Donuts MOD", "Donuts & Coffee", "POS MAD OVER DONUTS INORBIT MALAD", "POS"),
        ("Wow! Momo Foods Pvt Ltd", "Fast Food Dumplings", "UPI/WOW MOMO FOODS/icici", "UPI"),
        ("Tibbs Frankie Corner", "Street Food Wraps", "UPI/TIBBS FRANKIE/okhdfc", "UPI"),
        ("Khandani Rajdhani Thali", "Rajasthani Thali Dining", "POS RAJDHANI THALI ORION MALL BLR", "POS"),
        ("Pind Balluchi Mughlai Food", "North Indian Dhaba", "POS PIND BALLUCHI SEC 18 NOIDA", "POS"),
    ]
    for m_name, sub, narr_base, rail in food_merchants:
        for suffix in ["", " TABLE 12", " ORDER #891", " PKT"]:
            records.append({
                "description": f"{narr_base}{suffix}".strip(),
                "raw_merchant": m_name,
                "category": "Food & Dining",
                "subcategory": sub,
                "transaction_type": "expense",
                "rail": rail,
                "scenario_tag": "abbreviated_merchant",
                "ground_truth_rationale": "Commercial prepared meals, restaurant dining, food delivery services, bakeries, or beverage cafes.",
                "has_explicit_category_keyword": any(k in narr_base.lower() for k in ["cafe", "dining", "restaurant", "food", "bakery", "bistro"])
            })
            if len([r for r in records if r["category"] == "Food & Dining"]) >= 120:
                break

    # 5. GROCERIES (120 items)
    groceries_merchants = [
        ("Avenue Supermarts DMart", "Hypermarket Staples", "POS 481923 DMART READY WHITEFIELD BLR", "POS"),
        ("Reliance Smart Bazaar Super", "Supermarket Groceries", "POS 9812 RELIANCE SMART SEC 14 GGN", "POS"),
        ("Blinkit Commerce Instant", "10-Minute Grocery App", "UPI/BLINKIT GROCERY/axisbank", "UPI"),
        ("Zepto Kirana Marketplace", "Quick Grocery Delivery", "ZEPTO*ORDER849102 MUMBAI IN", "GATEWAY"),
        ("Swiggy Instamart Grocery", "Quick Mart Essentials", "SWIGGY*INSTAMART BLR 560034", "GATEWAY"),
        ("BigBasket Innovative Retail", "Online Supermarket", "RAZORPAY*BIGBASKET INNOVATIVE", "GATEWAY"),
        ("Nature's Basket Artisanal", "Gourmet Foods & Produce", "POS NATURES BASKET BANDRA WEST MUM", "POS"),
        ("Spencer's Retail Hyper", "Packaged Food & Staples", "POS SPENCERS RETAIL SOUTH CITY KOL", "POS"),
        ("Ratnadeep Supermarket Hyd", "Regional Grocery Chain", "POS 8192 RATNADEEP SUPERMARKET JUBILEE", "POS"),
        ("More Retail Consumer Store", "Supermarket Chain", "POS MORE RETAIL MAHADEVAPURA BLR", "POS"),
        ("Mother Dairy Fruit & Veg", "Milk & Daily Produce", "POS MOTHER DAIRY BOOTH 318 PATPARGANJ", "POS"),
        ("Safal Vegetable Booth Delhi", "Fresh Fruits & Veggies", "UPI/SAFAL VEGETABLE OUTLET/paytm", "UPI"),
        ("Nandini Milk Parlour KMF", "Dairy Staples Bangalore", "UPI/NANDINI MILK PARLOUR/sbi", "UPI"),
        ("Heritage Daily Dairy Parlour", "Dairy Essentials Hyderabad", "UPI/HERITAGE FRESH DAIRY/icici", "UPI"),
        ("Milkbasket Micro Delivery", "Daily Grocery Subscription", "RAZORPAY*MILKBASKET GURGAON", "GATEWAY"),
        ("Country Delight Fresh Milk", "Farm Milk & Eggs Home", "AUTOPAY/COUNTRY DELIGHT/9812", "NACH"),
        ("Organic India Wellness Store", "Organic Pulses & Grains", "POS ORGANIC INDIA INDIRANAGAR BLR", "POS"),
        ("BB Daily Morning Milk Bread", "Daily Essentials Drop", "UPI/BBDAILY SUBSCRIPTION/axisbank", "UPI"),
        ("Shreeji Kirana Merchant", "Local Provision Store", "UPI/SHREEJI PROVISION/okhdfc", "UPI"),
        ("Gupta Grain Store Sec 4", "Cereals & Cooking Oil", "POS GUPTA GRAIN STORE NOIDA", "POS"),
        ("Patel Brothers Kirana", "Spices & Dry Goods", "UPI/PATEL BROTHERS KIRANA/paytm", "UPI"),
        ("Nilgiri's Dairy Farm Store", "Southern Grocery Store", "POS NILGIRIS SUPERETTE BRIGADE RD", "POS"),
        ("MK Retail Provision Store", "Specialty Provisions", "POS MK RETAIL INDIRANAGAR BLR", "POS"),
        ("Namdhari's Fresh Farm Veg", "Fresh Greengrocer", "POS NAMDHARI FRESH KORAMANGALA BLR", "POS"),
        ("Licious Delightful Gourmet", "Fresh Meat & Poultry", "RAZORPAY*DELIGHTFUL LICIOUS BLR", "GATEWAY"),
        ("FreshToHome Foods Fishery", "Seafood & Farm Produce", "PAYU*FRESHTOHOME FOODS BLR", "GATEWAY"),
        ("Kolkata Fish Market Crates", "Local Wet Fish Market", "UPI/HOWRAH FISH COMMISS/sbi", "UPI"),
        ("Modern Bazaar Department Store", "Imported Groceries Delhi", "POS MODERN BAZAAR VASANT VIHAR DEL", "POS"),
        ("Easyday Club Supermarket", "Neighborhood Mart", "POS EASYDAY CLUB SEC 31 GURGAON", "POS"),
        ("Star Bazaar Trent Hypermarket", "Hypermarket Groceries", "POS STAR BAZAAR KALYAN NAGAR BLR", "POS"),
    ]
    for m_name, sub, narr_base, rail in groceries_merchants:
        for suffix in ["", " INV #819", " STAPLES", " STORE-04"]:
            records.append({
                "description": f"{narr_base}{suffix}".strip(),
                "raw_merchant": m_name,
                "category": "Groceries",
                "subcategory": sub,
                "transaction_type": "expense",
                "rail": rail,
                "scenario_tag": "unfamiliar_merchant",
                "ground_truth_rationale": "Supermarket purchases, raw cooking ingredients, fresh produce, dairy, bakery staples, and household grocery provisions.",
                "has_explicit_category_keyword": any(k in narr_base.lower() for k in ["grocery", "market", "bazaar", "supermarket", "store", "mart"])
            })
            if len([r for r in records if r["category"] == "Groceries"]) >= 120:
                break

    # 6. HEALTH & FITNESS (90 items)
    health_merchants = [
        ("Apollo Pharmacy Retail Store", "Prescription Drugs", "POS 4819 APOLLO PHARMACY INDIRANAGAR", "POS"),
        ("MedPlus Health Solutions", "Medicines & Surgical", "POS MEDPLUS PHARMACY T NAGAR CHENNAI", "POS"),
        ("Tata 1mg Healthcare E-Pharm", "Online Medicine Order", "RAZORPAY*TATA 1MG HEALTHCARE GGN", "GATEWAY"),
        ("PharmEasy Axelia Solutions", "Prescription Delivery", "PAYU*PHARMEASY AXELIA MUMBAI", "GATEWAY"),
        ("Netmeds Marketplace Private", "Online Pharmacy", "BILLDESK*NETMEDS RELIANCE CHENNAI", "GATEWAY"),
        ("Dr Lal PathLabs Diagnostics", "Blood & Pathology Tests", "POS 9812 DR LAL PATHLABS SEC 14 GGN", "POS"),
        ("Thyrocare Technologies Navi", "Preventive Lab Profiles", "RAZORPAY*THYROCARE TECH NAVI MUM", "GATEWAY"),
        ("SRL Diagnostics Metropolis", "Clinical Pathology", "POS SRL DIAGNOSTICS DADAR MUMBAI", "POS"),
        ("Max Super Speciality Hospital", "In-Patient Hospital Bill", "POS MAX HEALTHCARE SAKET NEW DELHI", "POS"),
        ("Fortis Healthcare Hospital", "Outpatient Consultation", "POS FORTIS MEMORIAL RESEARCH GGN", "POS"),
        ("Manipal Hospitals Enterprise", "Medical Specialist Fee", "POS MANIPAL HOSPITAL OLD AIRPORT BLR", "POS"),
        ("Narayana Hrudayalaya Cardiac", "Cardiology Clinic", "POS NARAYANA HRUDAYALAYA BOMMASANDRA", "POS"),
        ("Medanta The Medicity Gurgaon", "Hospital Surgical Care", "POS MEDANTA THE MEDICITY SEC 38 GGN", "POS"),
        ("Cult.fit Healthcare Fitness", "Gym Membership Workout", "RAZORPAY*CULT.FIT CUREFIT BLR", "GATEWAY"),
        ("Gold's Gym Fitness India", "Annual Gym Subscription", "POS GOLDS GYM BANDRA WEST MUMBAI", "POS"),
        ("Anytime Fitness 24/7 Club", "Neighborhood Gym", "AUTODEBIT/ANYTIME FITNESS IND/981", "NACH"),
        ("Talwalkars Better Value Fit", "Health Club Facilities", "POS TALWALKARS HEALTH CLUB PUNE", "POS"),
        ("Practo Technologies Consult", "Online Doctor Booking", "RAZORPAY*PRACTO TECH DOCTOR BLR", "GATEWAY"),
        ("Clove Dental Star Dental", "Dental Cleaning & Fillings", "POS CLOVE DENTAL CLINIC NOIDA SEC 18", "POS"),
        ("Dr Batra's Positive Health", "Homeopathic Treatment", "POS DR BATRAS HEALTH CLINIC MUM", "POS"),
        ("Kaya Skin Clinic Laser Care", "Dermatology Consultation", "POS KAYA SKIN CLINIC JUHU MUMBAI", "POS"),
        ("Sankara Nethralaya Eye Care", "Ophthalmology Clinic", "POS SANKARA NETHRALAYA CHENNAI", "POS"),
        ("Dr Agarwal's Eye Hospital", "Cataract & Vision Care", "POS DR AGARWALS EYE HOSP HYD", "POS"),
        ("HealthKart Bright Lifecare", "Protein & Supplements", "RAZORPAY*HEALTHKART GURGAON IN", "GATEWAY"),
        ("GNC Live Well Supplements", "Vitamins & Minerals", "POS GNC SUPPLEMENTS SELECT CITYWALK", "POS"),
    ]
    for m_name, sub, narr_base, rail in health_merchants:
        for suffix in ["", " RX #9182", " CONSULT", " LAB-09"]:
            records.append({
                "description": f"{narr_base}{suffix}".strip(),
                "raw_merchant": m_name,
                "category": "Health & Fitness",
                "subcategory": sub,
                "transaction_type": "expense",
                "rail": rail,
                "scenario_tag": "unfamiliar_merchant",
                "ground_truth_rationale": "Medical consultations, hospital bills, pharmacy medications, clinical diagnostic tests, gym memberships, or wellness supplements.",
                "has_explicit_category_keyword": any(k in narr_base.lower() for k in ["hospital", "clinic", "health", "pharma", "pharmacy", "gym", "lab"])
            })
            if len([r for r in records if r["category"] == "Health & Fitness"]) >= 90:
                break

    # 7. HOUSING (85 items)
    housing_merchants = [
        ("Prestige Lakeside Habitat HOA", "Apartment Maintenance", "NEFT-PRESTIGE LAKESIDE HABITAT-HDFC", "NEFT"),
        ("Sobha Dream Acres Society", "Quarterly Society Dues", "IMPS/98120391/SOBHA DREAM ACRES/ICICI", "IMPS"),
        ("MyGate Society ERP Portal", "Gated Community Maintenance", "BILLDESK*VIVANTHA MYGATE BLR", "GATEWAY"),
        ("NoBroker Pay Rent Transfer", "House Rent Payment", "RAZORPAY*NOBROKER RENT TRANSFER", "GATEWAY"),
        ("CRED RentPay Property Rent", "Residential Monthly Rent", "UPI/CRED.RENTPAY/axisbank", "UPI"),
        ("Mahanagar Gas Ltd PNG", "Piped Cooking Gas", "BILLDESK*MAHANAGAR GAS LTD MUMBAI", "GATEWAY"),
        ("Indraprastha Gas Limited IGL", "Domestic Piped Gas Bill", "BILLDESK*INDRAPRASTHA GAS DEL", "GATEWAY"),
        ("Adani Total Gas Residential", "PNG Household Supply", "AUTOPAY/ADANI TOTAL GAS PNG/9182", "NACH"),
        ("Bruhat Bengaluru Mahanagara", "Property Tax Municipal", "BBMP*PROPERTY TAX 2026-27 BLR", "GATEWAY"),
        ("Municipal Corp of Greater Mum", "BMC Property Tax", "MCGM*PROPERTY TAX DEPT WARD K", "GATEWAY"),
        ("DLF Phase 5 Condominium Assn", "Condo Maintenance Fee", "NEFT-DLF PHASE 5 CONDO ASSN-SBIN", "NEFT"),
        ("Godrej Properties Maintenance", "Residential Upkeep", "AUTODEBIT/GODREJ PROPERTIES HOA/88", "NACH"),
        ("Brigade Metropolis Residents", "Society Maintenance Charge", "NEFT-BRIGADE METROPOLIS RES-AXIS", "NEFT"),
        ("Hiranandani Gardens Powai HOA", "Estate Upkeep & Security", "IMPS/71920381/HIRANANDANI HOA/HDFC", "IMPS"),
        ("Urban Company Home Repairs", "Plumbing & Electrical Fix", "RAZORPAY*URBAN COMPANY HOME BLR", "GATEWAY"),
        ("Asian Paints Home Solutions", "House Painting & Waterproofing", "POS ASIAN PAINTS DECOR SHOP MUM", "POS"),
        ("Kajaria Ceramics Tile Depot", "Flooring & Bathroom Tiles", "POS KAJARIA CERAMICS DEALER GGN", "POS"),
        ("Godrej Locks & Architectural", "Home Security Fixtures", "POS GODREJ INTERIO LOCKS BLR", "POS"),
        ("Nirala Estate Resident Welfare", "RWA Society Maintenance", "UPI/NIRALA ESTATE RWA/sbi", "UPI"),
        ("Jaypee Greens Kasa Society", "Township Maintenance Fee", "NEFT-JAYPEE GREENS RWA NOIDA-PNB", "NEFT"),
        ("Puravankara Projects Maintenance", "Apartment Sinking Fund", "AUTODEBIT/PURAVANKARA SOCIETY/09", "NACH"),
        ("Housejoy Home Maintenance", "Carpentry & Pest Control", "PAYU*SARVALOKA HOUSEJOY BLR", "GATEWAY"),
    ]
    for m_name, sub, narr_base, rail in housing_merchants:
        for suffix in ["", " APT 402", " Q4 MAINT", " FLT-88"]:
            records.append({
                "description": f"{narr_base}{suffix}".strip(),
                "raw_merchant": m_name,
                "category": "Housing",
                "subcategory": sub,
                "transaction_type": "expense",
                "rail": rail,
                "scenario_tag": "abbreviated_merchant",
                "ground_truth_rationale": "Apartment maintenance fees, housing society dues, residential rent payments, property taxes, or domestic piped natural gas.",
                "has_explicit_category_keyword": any(k in narr_base.lower() for k in ["rent", "society", "maint", "property", "hoa", "condo", "estate"])
            })
            if len([r for r in records if r["category"] == "Housing"]) >= 85:
                break

    # 8. INCOME (95 items)
    income_merchants = [
        ("Tata Consultancy Services Ltd", "Monthly Salary Remittance", "CMS/SALARY/TATA CONSULTANCY/EMP48192", "NEFT"),
        ("Infosys Limited Payroll Cell", "Monthly Payroll Credit", "ACH CR-INFOSYS LIMITED-SALARY-NOV26", "NACH"),
        ("Wipro Limited Monthly Salary", "Wages & Allowances", "CMS/SAL/WIPRO LIMITED/OCTOBER PAY", "NEFT"),
        ("Accenture Solutions Pvt Ltd", "Net Salary Credit", "ACH CR-ACCENTURE SOLUTIONS-PAYROLL", "NACH"),
        ("HCL Technologies Ltd Salary", "Corporate Monthly Salary", "CMS/SALARY/HCL TECH CORP/EMP91028", "NEFT"),
        ("Reliance Industries Dividend", "Equity Dividend Credit", "ACH CR-RELIANCE IND LTD-DIVIDEND", "NACH"),
        ("Tata Motors Ltd Share Dividend", "Interim Share Dividend", "ACH CR-TATA MOTORS LIMITED-DIV", "NACH"),
        ("ITC Limited Shareholder Payout", "Annual Equity Dividend", "ACH CR-ITC LIMITED-FINAL DIVIDEND", "NACH"),
        ("State Bank of India Interest", "Savings Account Interest", "INT PD: SB A/C 981273819203 FOR Q3", "POS"),
        ("HDFC Bank Quarterly Interest", "Quarterly SB Interest", "CREDIT INTEREST SB CAPITALIZED", "POS"),
        ("ICICI Bank Term Deposit Int", "Fixed Deposit Interest Credit", "CREDIT: MONTHLY INT ON FD 481920", "POS"),
        ("Upwork Escrow Inc Retainer", "Freelance Software Contract", "WIRE CR-UPWORK ESCROW INC USA-USD", "NEFT"),
        ("Fiverr International Payout", "Freelance Graphic Design", "PAYPAL CR *FIVERR INTERNATIONAL TEL", "GATEWAY"),
        ("Razorpay Settlement Payout", "Merchant Business Inflow", "RAZORPAY*PAYOUT SETTLEMENT MERCHANT", "GATEWAY"),
        ("Stripe Technology Payout", "SaaS Software Customer Inflow", "STRIPE PAYOUTS-TRANSFER-IN-48192", "GATEWAY"),
        ("Govt of India Income Tax Refund", "Direct Tax Assessment Refund", "CMP/REFUND/CENTRAL BOARD DIR TAXES", "NEFT"),
        ("Tenant Rent Monthly Transfer", "Rental Property Inflow", "IMPS/P2A/81920381/TENANT AMIT RENT/SBI", "IMPS"),
        ("Flat Rental Income NEFT Credit", "Residential Tenant Rent", "NEFT-RENT PAYMENT FOR FLAT 501-HDFC", "NEFT"),
        ("Consulting Retainer Tech Advisory", "Professional Service Fee", "NEFT-TECH ADVISORY RETAINER-CORP", "NEFT"),
        ("EPFO Pension Monthly Annuity", "Govt Pension Credit", "ACH CR-EPFO PENSION SCHEME EPS95", "NACH"),
    ]
    for m_name, sub, narr_base, rail in income_merchants:
        for suffix in ["", " CR-091", " VAL 2026", " BATCH-8"]:
            records.append({
                "description": f"{narr_base}{suffix}".strip(),
                "raw_merchant": m_name,
                "category": "Income",
                "subcategory": sub,
                "transaction_type": "income",
                "rail": rail,
                "scenario_tag": "salary_income",
                "ground_truth_rationale": "Salaries, consulting remuneration, stock dividends, bank interest credits, tax refunds, or incoming rental income.",
                "has_explicit_category_keyword": any(k in narr_base.lower() for k in ["salary", "payroll", "dividend", "interest", "refund", "rent"])
            })
            if len([r for r in records if r["category"] == "Income"]) >= 95:
                break

    # 9. LIFESTYLE & ENTERTAINMENT (90 items)
    life_merchants = [
        ("PVR INOX Limited Multiplex", "Movie Cinema Tickets", "POS 48192 PVR INOX SELECT CITYWALK", "POS"),
        ("BookMyShow Bigtree Ent", "Concert & Movie Booking", "RAZORPAY*BIGTREE BOOKMYSHOW MUMBAI", "GATEWAY"),
        ("Cinepolis India Cinemas", "Multiplex Screenings", "POS CINEPOLIS SEASONS MALL PUNE", "POS"),
        ("MakeMyTrip India Lodging", "Hotel Room Reservation", "PAYU*MAKEMYTRIP HOTELS BLR", "GATEWAY"),
        ("Goibibo Ibibo Group Hotel", "Resort Stay Booking", "RAZORPAY*GOIBIBO LODGE GURGAON", "GATEWAY"),
        ("Agoda International Hotel", "Overseas Vacation Stay", "POS DEBIT AGODA COMPANY SINGAPORE", "POS"),
        ("Taj Hotels Indian Hotels Co", "Luxury Hotel Stay & Dining", "POS TAJ MAHAL PALACE COLABA MUM", "POS"),
        ("Marriott Hotels India", "Hotel Accommodation", "POS JW MARRIOTT JUKAR BLR", "POS"),
        ("Wonderla Holidays Amusement", "Water & Theme Park", "POS WONDERLA AMUSEMENT PARK BLR", "POS"),
        ("Imagicaa Theme Park Khopoli", "Adventure Theme Park", "POS IMAGICAA WORLD KHOPOLI MH", "POS"),
        ("Steam Valve Video Games", "Digital PC Gaming", "PAYPAL *VALVE STEAM GAMES LUX", "GATEWAY"),
        ("PlayStation Network Sony", "PS5 Video Game Store", "POS SONY PLAYSTATION NETWORK IND", "POS"),
        ("Smaaash Entertainment Gaming", "Bowling & VR Arcade", "POS SMAAASH GAMING CYBERHUB GGN", "POS"),
        ("Timezone Entertainment Center", "Family Arcade Center", "POS TIMEZONE ARCADE INORBIT MALL", "POS"),
        ("Club Mahindra Holiday Resort", "Vacation Timeshare Resort", "AUTODEBIT/CLUB MAHINDRA RESORT/91", "NACH"),
        ("Sterling Holiday Resorts", "Hill Station Resort", "NEFT-STERLING RESORTS OOTY-HDFC01", "NEFT"),
        ("NCPA National Centre Arts", "Theatre & Musical Events", "POS NCPA AUDITORIUM NARIMAN PT MUM", "POS"),
        ("Prithvi Theatre Cafe Mumbai", "Cultural Drama Shows", "POS PRITHVI THEATRE JUHU MUMBAI", "POS"),
        ("Smaaash Sports Bar & Bowling", "Sports Entertainment", "POS 8192 SMAAASH SPORTS INORBIT HYD", "POS"),
        ("KidZania Educational Park", "Children Indoor Theme Park", "POS KIDZANIA R CITY MALL GHATKOPAR", "POS"),
    ]
    for m_name, sub, narr_base, rail in life_merchants:
        for suffix in ["", " SHOW-2", " TKT-09", " RES-819"]:
            records.append({
                "description": f"{narr_base}{suffix}".strip(),
                "raw_merchant": m_name,
                "category": "Lifestyle & Entertainment",
                "subcategory": sub,
                "transaction_type": "expense",
                "rail": rail,
                "scenario_tag": "unfamiliar_merchant",
                "ground_truth_rationale": "Cinemas, movie bookings, concert tickets, hotels, resorts, theme parks, video games, or bowling arcades.",
                "has_explicit_category_keyword": any(k in narr_base.lower() for k in ["hotel", "lodge", "resort", "park", "game", "theatre", "cinema", "show"])
            })
            if len([r for r in records if r["category"] == "Lifestyle & Entertainment"]) >= 90:
                break

    # 10. SHOPPING (120 items)
    shop_merchants = [
        ("Amazon India Marketplace", "Online E-Commerce", "AMZN MKTPLACE IN*RET481920 BANGALORE", "GATEWAY"),
        ("Flipkart Internet Private", "Online E-Commerce", "FLIPKART*ORDER81920381 BENGALURU", "GATEWAY"),
        ("Myntra Designs Private Ltd", "Apparel & Fashion", "PAYU*MYNTRA DESIGNS FASHION BLR", "GATEWAY"),
        ("Tata CLiQ E-Commerce Retail", "Lifestyle & Footwear", "RAZORPAY*TATA UNISTORE CLIQ MUMBAI", "GATEWAY"),
        ("Nykaa FSN E-Commerce", "Cosmetics & Beauty Care", "BILLDESK*FSN ECOMMERCE NYKAA MUM", "GATEWAY"),
        ("Ajio Reliance Retail Apparel", "Clothing & Fashion", "POS RELIANCE AJIO ONLINE RETAIL MUM", "POS"),
        ("Croma Infiniti Retail Electronics", "Electronics & Appliances", "POS CROMA MEGASTORE SOUTH EXT DEL", "POS"),
        ("Reliance Digital Consumer Elec", "Home Tech & Laptops", "POS RELIANCE DIGITAL PHOENIX PUNE", "POS"),
        ("Vijay Sales Consumer Durables", "Air Conditioners & Tech", "POS VIJAY SALES BANDRA LINKING RD", "POS"),
        ("Zara Inditex Fashion India", "Ready-Made Garments", "POS ZARA RETAIL SELECT CITYWALK DEL", "POS"),
        ("H&M Hennes & Mauritz Retail", "Casual Fashion Apparel", "POS HM HENNES MAURITZ VR MALL BLR", "POS"),
        ("Fabindia Overseas Private Ltd", "Ethnic Garments & Home", "POS FABINDIA HERITAGE CONNAUGHT DEL", "POS"),
        ("Manyavar Vedant Fashions", "Ethnic Wedding Wear", "POS MANYAVAR VEDANT PARK ST KOL", "POS"),
        ("Decathlon Sports India", "Sporting Goods & Cycles", "POS DECATHLON SPORTS SARJAPUR BLR", "POS"),
        ("Bata India Shoe Retail", "Footwear & Leather Goods", "POS BATA INDIA FLAGSHIP BRIGADE RD", "POS"),
        ("Metro Shoes Retail Chain", "Formal Footwear & Bags", "POS METRO SHOES LINKING RD MUMBAI", "POS"),
        ("Titan Company Watch Studio", "Watches & Clocks", "POS WORLD OF TITAN MG ROAD BLR", "POS"),
        ("Tanishq Jewellery Titan Co", "Gold & Diamond Jewellery", "POS TANISHQ JEWELLERY JUBILEE HILLS", "POS"),
        ("Malabar Gold & Diamonds", "Jewellery & Silverware", "POS MALABAR GOLD SOMAJIGUDA HYD", "POS"),
        ("Kalyan Jewellers India", "Gold Ornaments & Bullion", "POS KALYAN JEWELLERS T NAGAR CHE", "POS"),
        ("IKEA India Furniture Store", "Home Furniture & Decor", "POS IKEA INDIA STORE NAGASANDRA BLR", "POS"),
        ("Home Centre Landmark Group", "Furnishing & Bedding", "POS HOME CENTRE ORION MALL BLR", "POS"),
        ("Urban Ladder Furniture Home", "Online Furniture Order", "RAZORPAY*RELIANCE URBAN LADDER BLR", "GATEWAY"),
        ("Pepperfry Trenduts Online", "Home Decor & Lighting", "PAYU*PEPPERFRY TRENDSUTS MUMBAI", "GATEWAY"),
        ("Hamleys Reliance Brands Toy", "Toys & Board Games", "POS HAMLEYS TOY STORE HIGH STREET MUM", "POS"),
        ("Lenskart Solutions Private", "Eyeglasses & Contact Lenses", "RAZORPAY*VALYOO LENSKART FARIDABAD", "GATEWAY"),
        ("Ray-Ban Luxottica India", "Sun Glasses & Frames", "POS RAY-BAN SUNGLASS STORE PHOENIX", "POS"),
        ("FirstCry Brainbees Solutions", "Baby Products & Diapers", "PAYU*BRAINBEES FIRSTCRY PUNE IN", "GATEWAY"),
    ]
    for m_name, sub, narr_base, rail in shop_merchants:
        for suffix in ["", " RETAIL #09", " MALL BLR", " ORD-481"]:
            records.append({
                "description": f"{narr_base}{suffix}".strip(),
                "raw_merchant": m_name,
                "category": "Shopping",
                "subcategory": sub,
                "transaction_type": "expense",
                "rail": rail,
                "scenario_tag": "abbreviated_merchant",
                "ground_truth_rationale": "Apparel, electronics, personal footwear, watches, online e-commerce merchandise, furniture, or toys.",
                "has_explicit_category_keyword": any(k in narr_base.lower() for k in ["shop", "store", "retail", "market", "jewellery", "furniture", "shoes"])
            })
            if len([r for r in records if r["category"] == "Shopping"]) >= 120:
                break

    # 11. SOFTWARE & SUBSCRIPTIONS (95 items)
    soft_merchants = [
        ("Amazon Web Services AWS", "Cloud Infrastructure Compute", "POS DEBIT AWS CLOUD SERVICES IN", "POS"),
        ("Google Cloud Platform GCP", "Cloud Servers & Storage", "GOOGLE*CLOUD SERVICES G.CO/HELPPAY", "GATEWAY"),
        ("Microsoft Azure India", "Cloud Computing & DB", "MSFT *AZURE CLOUD SERVICES BLR", "GATEWAY"),
        ("Zoho Corporation Private Ltd", "Cloud CRM & Mail Suite", "RAZORPAY*ZOHO CORP CHENNAI IN", "GATEWAY"),
        ("GitHub Developer Subscription", "Git Code Hosting & CI", "POS DEBIT GITHUB INC SAN FRANCISCO", "POS"),
        ("OpenAI ChatGPT Plus Subscription", "AI LLM Subscription", "RAZORPAY*OPENAI SUBSCRIPTION CA", "GATEWAY"),
        ("Anthropic Claude Pro Plan", "AI Reasoning Subscription", "STRIPE*ANTHROPIC PBC SAN FRAN", "GATEWAY"),
        ("Canva Graphic Design Pty", "Design Software Subscription", "POS DEBIT CANVA PTY LTD SYDNEY AU", "POS"),
        ("Figma Collaborative Design", "UI/UX Software License", "STRIPE*FIGMA INC SAN FRANCISCO", "GATEWAY"),
        ("Atlassian Jira Confluence", "Product Management Tools", "POS DEBIT ATLASSIAN SYDNEY NSW", "POS"),
        ("Slack Technologies Salesforce", "Team Communication SaaS", "POS DEBIT SLACK TECHNOLOGIES INC", "POS"),
        ("Notion Labs Workspace Plan", "Knowledge Base & Notes", "STRIPE*NOTION LABS INC SAN FRAN", "GATEWAY"),
        ("JetBrains IDE Tools All Products", "Developer IDE Software", "POS JETBRAINS S.R.O. PRAGUE CZ", "POS"),
        ("DigitalOcean Cloud Hosting", "Cloud Droplets & VPS", "POS DIGITALOCEAN INC NEW YORK NY", "POS"),
        ("Hostinger International Domains", "Web Domain & cPanel", "PAYU*HOSTINGER WEB SERVICES IN", "GATEWAY"),
        ("GoDaddy India Domains & SSL", "Domain Name Registration", "RAZORPAY*GODADDY DOMAINS IN", "GATEWAY"),
        ("Netflix India Streaming Media", "OTT Video Streaming", "SI/NACH/NETFLIX ENTERTAINMENT IN", "NACH"),
        ("Spotify India Premium Audio", "Music Streaming Subscription", "AUTOPAY/SPOTIFY INDIA MUMBAI/918", "NACH"),
        ("Apple Services Apple Music", "iCloud Storage & Apps", "APPLE.COM/BILL ITUNES ICLOUD IN", "GATEWAY"),
        ("YouTube Premium Family Plan", "Ad-Free Video Streaming", "GOOGLE*YOUTUBE PREMIUM G.CO/HELPP", "GATEWAY"),
        ("Disney+ Hotstar Subscription", "Live Cricket & OTT Stream", "BILLDESK*NOVI DIGITAL HOTSTAR MUM", "GATEWAY"),
        ("SonyLIV Sony Pictures India", "Sony Sports & Web Shows", "RAZORPAY*SONYLIV CULVER MAX MUM", "GATEWAY"),
        ("JioCinema Premium Viacom18", "OTT Streaming HBO Peacock", "UPI/JIOCINEMA SUBS/jio", "UPI"),
        ("Zee5 Zee Entertainment", "Regional OTT Streaming", "PAYU*ZEE ENTERTAINMENT ENT MUM", "GATEWAY"),
        ("The Ken Digital Media News", "Independent Tech Journalism", "STRIPE*THE KEN PEAK VENTURES BLR", "GATEWAY"),
        ("The Morning Context Tech", "Business Journalism Sub", "RAZORPAY*THE MORNING CONTEXT IN", "GATEWAY"),
    ]
    for m_name, sub, narr_base, rail in soft_merchants:
        for suffix in ["", " SAAS-01", " MONTHLY", " LIC-48"]:
            records.append({
                "description": f"{narr_base}{suffix}".strip(),
                "raw_merchant": m_name,
                "category": "Software & Subscriptions",
                "subcategory": sub,
                "transaction_type": "expense",
                "rail": rail,
                "scenario_tag": "recurring_mandate",
                "ground_truth_rationale": "Cloud servers, developer tooling, generative AI, SaaS productivity licenses, domain registrations, or digital streaming media.",
                "has_explicit_category_keyword": any(k in narr_base.lower() for k in ["cloud", "software", "subs", "subscription", "saas", "hosting"])
            })
            if len([r for r in records if r["category"] == "Software & Subscriptions"]) >= 95:
                break

    # 12. TRANSPORTATION (110 items)
    trans_merchants = [
        ("Indian Oil Corporation Petrol", "Motor Fuel Gasoline", "POS 481920 IOCL COCO PETROL SEC 29 GGN", "POS"),
        ("Bharat Petroleum Petrol Pump", "Vehicle Fuel Refill", "POS BPCL FUEL OUTLET AIRPORT RD BLR", "POS"),
        ("Hindustan Petroleum Station", "High Speed Diesel", "POS HPCL RETAIL PUMP S V ROAD MUM", "POS"),
        ("Shell India Fuel Station", "V-Power Petrol & Air", "POS SHELL INDIA FUEL WHITEFIELD BLR", "POS"),
        ("Nayara Energy Petrol Station", "Diesel & Lubricants", "POS NAYARA ENERGY HIGHWAY OUTLET GUJ", "POS"),
        ("FASTag Toll Electronic Recharge", "Highway Toll Collection", "NETC FASTAG RECHARGE*IHMCL MUM", "GATEWAY"),
        ("NHAI Toll Plaza Electronic", "National Highway Toll", "POS TOLL PLAZA KHERKI DAULA GGN NH48", "POS"),
        ("Delhi Metro Rail DMRC Card", "Subway Transit Recharge", "POS DMRC METRO SMARTCARD RAJIV CHOWK", "POS"),
        ("Bangalore Metro Rail BMRCL", "Namma Metro Smart Card", "POS BMRCL METRO STATION MAJESTIC BLR", "POS"),
        ("Mumbai Metro One Private Ltd", "Urban Metro Transit", "POS MUMBAI METRO GHATKOPAR STATION", "POS"),
        ("Hyderabad Metro L&T Metro", "Metro Rail Fare", "POS L&T HYDERABAD METRO AMEERPET", "POS"),
        ("Chennai Metro Rail Limited", "CMRL Transit Card", "POS CMRL CHENNAI CENTRAL METRO", "POS"),
        ("Indian Railway IRCTC Web Booking", "Intercity Passenger Rail", "IRCTC*RAILWAY TICKET E-RESERVATION NEW", "GATEWAY"),
        ("Air India Limited Aviation", "Domestic & Overseas Flights", "AIR INDIA TICKET BOOKING AIRPORT GGN", "GATEWAY"),
        ("InterGlobe Aviation IndiGo", "Low Cost Flight Tickets", "INDIGO*AIR TKT 6E 48192 GURGAON IN", "GATEWAY"),
        ("SpiceJet Limited Airline", "Domestic Air Travel", "BILLDESK*SPICEJET AIRWAY BOOKING", "GATEWAY"),
        ("Vistara TATA SIA Airlines", "Full Service Flight Booking", "RAZORPAY*TATA SIA VISTARA FLIGHTS", "GATEWAY"),
        ("Uber India Systems Cab Ride", "On-Demand Urban Taxi", "UBER*TRIP PENDING HELP.UBER.COM IN", "GATEWAY"),
        ("Ola Cabs ANI Technologies", "Auto & Prime Cab Booking", "PAYU*ANI TECHNOLOGIES OLA CABS BLR", "GATEWAY"),
        ("Rapido Roppen Transportation", "Bike Taxi & Auto Booking", "UPI/RAPIDO ROADS/axisbank", "UPI"),
        ("BluSmart Mobility Electric Cabs", "EV Airport Taxi Booking", "RAZORPAY*BLUSMART ELECTRIC GGN", "GATEWAY"),
        ("Yulu Bikes Micro Mobility", "Electric Scooter Rental", "UPI/YULU BIKES BLR/icici", "UPI"),
        ("RedBus Ibibo Group Intercity", "Interstate Bus Transport", "RAZORPAY*IBIBO REDBUS BUS TKT BLR", "GATEWAY"),
        ("VRL Travels Intercity Bus", "Long Distance Sleeper Bus", "POS VRL TRAVELS BUS STAND ANAND RAO", "POS"),
        ("SRS Travels Karnataka Road", "Interstate Highway Transit", "POS SRS TRAVELS KALASIPALYA BLR", "POS"),
        ("Maruti Suzuki Arena Service", "Vehicle Periodic Service", "POS MARUTI SERVICE STATION OKHLA DEL", "POS"),
        ("Hyundai Motor Service Center", "Automobile Oil & Brakes", "POS ADVAITH HYUNDAI WORKSHOP BLR", "POS"),
        ("Exide Battery Authorized Dealer", "Car Battery Replacement", "POS EXIDE BATTERY POWER HOUSE NOIDA", "POS"),
        ("CEAT Tyres Shoppe Wheel Align", "Tyres & Puncture Repair", "POS CEAT TYRES SHOPPE S V ROAD MUM", "POS"),
    ]
    for m_name, sub, narr_base, rail in trans_merchants:
        for suffix in ["", " PUMP #4", " TKT-891", " RIDE-02"]:
            records.append({
                "description": f"{narr_base}{suffix}".strip(),
                "raw_merchant": m_name,
                "category": "Transportation",
                "subcategory": sub,
                "transaction_type": "expense",
                "rail": rail,
                "scenario_tag": "unfamiliar_merchant",
                "ground_truth_rationale": "Automotive fuel, highway tolls, metro rail cards, railway bookings, airline tickets, rideshares, auto repairs, or interstate buses.",
                "has_explicit_category_keyword": any(k in narr_base.lower() for k in ["metro", "rail", "taxi", "cab", "toll", "petrol", "fuel", "transit", "ticket", "bus"])
            })
            if len([r for r in records if r["category"] == "Transportation"]) >= 110:
                break

    # 13. UNCATEGORIZED (85 items)
    uncat_descriptions = [
        ("Unknown P2P UPI Transfer", "Uncategorized", "UPI/481920381029/RAVI SHANKAR/okaxis", "UPI"),
        ("Obscure Terminal POS Swipe", "Uncategorized", "POS DEBIT TXN #91823 TERMINAL 48192", "POS"),
        ("Generic Internal Bank Debit", "Uncategorized", "INTERNAL DEBIT REFERENCE NO 981273910", "POS"),
        ("Generic IMPS Account Transfer", "Uncategorized", "IMPS/P2A/819203810291/MISC BENEFICIARY", "IMPS"),
        ("Unidentified Vendor Payment", "Uncategorized", "NEFT-VENDOR ADVANCE PAYMENT-001928", "NEFT"),
        ("Ambiguous UPI Merchant Handle", "Uncategorized", "UPI/9812039182@ybl/MERCHANT REF 481", "UPI"),
        ("Vague Cash Settlement Entry", "Uncategorized", "SETTLEMENT CR DEBIT ENTRY 0091823", "POS"),
        ("Generic Debit Memo Entry", "Uncategorized", "DEBIT MEMO: CORRECTION ADJUSTMENT 8192", "POS"),
        ("Incomplete Narration Rail Code", "Uncategorized", "DR/0091823/TP/HDFC0000060/REF#9182", "POS"),
        ("Atm Cash Withdrawal Self", "Uncategorized", "ATM WDL/ATM CASH/ATM ID 481920/SBI BLR", "ATM"),
        ("Cash Dispense NFS Network", "Uncategorized", "CASH WDL-NFS-91820391-PNB-DELHI SEC 18", "ATM"),
        ("P2P Payment to Friend", "Uncategorized", "UPI/829102938102/AMIT KUMAR/paytm", "UPI"),
        ("Self Account Fund Movement", "Uncategorized", "FT/SELF/SAVINGS TO PPF A/C 981273910", "POS"),
        ("Sweep Transfer to Liquid A/C", "Uncategorized", "AUTO SWEEP TRANSFER FROM SB TO MOD", "POS"),
        ("Reverse Sweep MOD Liquidation", "Uncategorized", "AUTO REVERSE SWEEP BREAK DEBIT 9182", "POS"),
        ("Ambiguous Payment Gateway Code", "Uncategorized", "PAYU*INTERNET COMMERCE GGN 81923", "GATEWAY"),
        ("Vague E-Commerce Terminal", "Uncategorized", "RAZORPAY*GATEWAY CHECKOUT SEC 9182", "GATEWAY"),
        ("BillDesk Generic Utility Desk", "Uncategorized", "BILLDESK*ELECTRONIC DESK MUMBAI", "GATEWAY"),
        ("Card Swipe at Unnamed Mall POS", "Uncategorized", "POS 48192019 MERCHANT SWIPE TERMINAL", "POS"),
        ("Inter-branch Account Settlement", "Uncategorized", "INTER BRANCH CLEARING DEBIT CHQ 9102", "POS"),
        ("Unspecified Bank Sundry Debit", "Uncategorized", "SUNDRY EXPENSE CLEARING TXN 481920", "POS"),
        ("UPI Person to Merchant Noise", "Uncategorized", "UPI-481920381029-KIRAN-AIRTEL-48192", "UPI"),
    ]
    for m_name, sub, narr_base, rail in uncat_descriptions:
        for suffix in ["", " NOISE_REF", " 0912", " CODE-9"]:
            records.append({
                "description": f"{narr_base}{suffix}".strip(),
                "raw_merchant": m_name,
                "category": "Uncategorized",
                "subcategory": sub,
                "transaction_type": "expense",
                "rail": rail,
                "scenario_tag": "ambiguous_narration",
                "ground_truth_rationale": "Ambiguous, multi-purpose, unidentifiable vendor string, inter-account transfer, or generic ATM cash withdrawal without merchant context.",
                "has_explicit_category_keyword": False
            })
            if len([r for r in records if r["category"] == "Uncategorized"]) >= 85:
                break

    # 14. UTILITIES (95 items)
    util_merchants = [
        ("BESCOM Bangalore Electricity", "Electric Utility Bill", "BILLDESK*BESCOM ONLINE BILL BANGALORE", "GATEWAY"),
        ("Tata Power DDL North Delhi", "Household Power Supply", "BILLDESK*TATA POWER DDL NEW DELHI", "GATEWAY"),
        ("MSEDCL Maharashtra Electric", "Power Bill Payment", "RAZORPAY*MSEDCL ELECTRICITY MUMBAI", "GATEWAY"),
        ("BSES Rajdhani Power Limited", "Electricity Domestic Bill", "BILLDESK*BSES RAJDHANI POWER DEL", "GATEWAY"),
        ("BSES Yamuna Power Limited", "City Power Bill", "PAYU*BSES YAMUNA POWER DELHI", "GATEWAY"),
        ("TSSPDCL Southern Power Hyd", "State Electricity Bill", "BILLDESK*TSSPDCL HYDERABAD ELECTRIC", "GATEWAY"),
        ("WBSEDCL West Bengal Electric", "State Power Utility", "BILLDESK*WBSEDCL ELECTRICITY KOL", "GATEWAY"),
        ("UPPCL Uttar Pradesh Power", "Electricity Bill Rural", "BILLDESK*UPPCL ELECTRICITY LUCKNOW", "GATEWAY"),
        ("Delhi Jal Board Water Utility", "Piped Municipal Water", "BILLDESK*DELHI JAL BOARD WATER DEL", "GATEWAY"),
        ("BWSSB Bangalore Water Supply", "Water & Sewage Utility", "BILLDESK*BWSSB WATER BILL BANGALORE", "GATEWAY"),
        ("Hyderabad Metropolitan Water", "Municipal Water Bill", "BILLDESK*HMWSSB WATER SUPPLY HYD", "GATEWAY"),
        ("Airtel Prepaid Mobile Recharge", "Cellular Phone Plan", "AIRTEL*PREPAID RECHARGE 9810291029", "GATEWAY"),
        ("Airtel Postpaid & Broadband", "Cellular Postpaid Bill", "BILLDESK*BHARTI AIRTEL POSTPAID GGN", "GATEWAY"),
        ("Jio Prepaid Mobile Recharge", "Cellular Mobile Recharge", "JIO*MOBILE PREPAID RECHARGE MUM", "GATEWAY"),
        ("Jio Fiber Home Broadband", "Fiber Optic Internet", "AUTOPAY/JIO FIBER RECHARGE/98201", "NACH"),
        ("Vodafone Idea Vi Postpaid", "Cellular Telephony Bill", "BILLDESK*VODAFONE IDEA POSTPAID MUM", "GATEWAY"),
        ("ACT Fibernet Atria Convergence", "High Speed Fiber Internet", "RAZORPAY*ACT FIBERNET BILLING BLR", "GATEWAY"),
        ("Tata Play Tata Sky DTH", "Satellite TV Recharge", "BILLDESK*TATA PLAY DTH RECHARGE MUM", "GATEWAY"),
        ("Dish TV India DTH Recharge", "Direct To Home Satellite", "RAZORPAY*DISH TV INDIA RECHARGE", "GATEWAY"),
        ("Airtel Digital TV DTH", "DTH Television Service", "BILLDESK*AIRTEL DIGITAL TV GGN", "GATEWAY"),
        ("Hathway Cable & Datacom", "Cable TV & Broadband", "BILLDESK*HATHWAY BROADBAND MUM", "GATEWAY"),
        ("Spectranet Fiber Broadband", "Home Internet Connection", "RAZORPAY*SPECTRANET BROADBAND GGN", "GATEWAY"),
        ("Indane LPG Cylinder Booking", "Domestic Bottled Gas", "IOCL*INDANE REFILL BOOKING DEL", "GATEWAY"),
        ("Bharat Gas LPG Booking BPCL", "Bottled Kitchen Gas", "BPCL*BHARAT GAS CYLINDER REFILL", "GATEWAY"),
        ("HP Gas Bottled LPG Refill", "Cylinder Gas Refill", "HPCL*HP GAS REFILL ONLINE MUM", "GATEWAY"),
    ]
    for m_name, sub, narr_base, rail in util_merchants:
        for suffix in ["", " CA-9182", " BILL-NOV", " BLR"]:
            records.append({
                "description": f"{narr_base}{suffix}".strip(),
                "raw_merchant": m_name,
                "category": "Utilities",
                "subcategory": sub,
                "transaction_type": "expense",
                "rail": rail,
                "scenario_tag": "recurring_mandate",
                "ground_truth_rationale": "Electricity distribution, municipal piped water, mobile recharges, fiber broadband internet, DTH cable, or bottled LPG cylinders.",
                "has_explicit_category_keyword": any(k in narr_base.lower() for k in ["power", "electric", "electricity", "water", "recharge", "broadband", "fiber", "gas", "utility", "bill"])
            })
            if len([r for r in records if r["category"] == "Utilities"]) >= 95:
                break

    # Add Unique IDs and shuffle
    random.shuffle(records)
    for idx, r in enumerate(records, 1):
        r["eval_id"] = f"FINORA_EVAL_{idx:05d}"
        r["dataset_version"] = "1.0.0"

    return records


def verify_split_isolation(eval_df: pd.DataFrame) -> None:
    """Rigorous check that evaluation items do not overlap with training/test splits."""
    if not EXISTING_SPLITS_DIR.exists():
        print("Existing splits directory not found on D: drive, skipping parquet diff check.")
        return

    print("Checking isolation against existing splits in D:\\FINORA_DATA...")
    for split_name in ["train.parquet", "val.parquet", "test.parquet"]:
        p = EXISTING_SPLITS_DIR / split_name
        if not p.exists():
            continue
        existing_df = pq.read_table(p, columns=["description"]).to_pandas()
        existing_descs = set(existing_df["description"].str.strip().str.casefold())

        overlap = eval_df[eval_df["description"].str.strip().str.casefold().isin(existing_descs)]
        assert len(overlap) == 0, f"Critical contamination: {len(overlap)} evaluation rows overlap with {split_name}!"

    print("✅ Verified 100% leak-free isolation: zero descriptions overlap with existing splits.")


def main():
    print("Generating Independent Transaction Intelligence Evaluation Dataset...")
    records = build_evaluation_pool()
    df = pd.DataFrame(records)

    print(f"Total evaluation records generated: {len(df):,}")
    print("\nCategory Distribution:")
    for cat, cnt in df["category"].value_counts().items():
        print(f"  {cat:<28}: {cnt:>4} records ({cnt/len(df)*100:.1f}%)")

    print("\nScenario Breakdown:")
    for scn, cnt in df["scenario_tag"].value_counts().items():
        print(f"  {scn:<28}: {cnt:>4} records ({cnt/len(df)*100:.1f}%)")

    print("\nPayment Rail Breakdown:")
    for rail, cnt in df["rail"].value_counts().items():
        print(f"  {rail:<28}: {cnt:>4} records ({cnt/len(df)*100:.1f}%)")

    # Verify zero overlap
    verify_split_isolation(df)

    # Save to local and mirrored paths
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    local_parquet = OUTPUT_DIR / "finora_independent_eval_v1.parquet"
    local_json = OUTPUT_DIR / "finora_independent_eval_v1.json"

    df.to_parquet(local_parquet, index=False)
    with open(local_json, "w", encoding="utf-8") as f:
        json.dump(records, f, indent=2)

    print(f"\nSaved local evaluation dataset:")
    print(f"  Parquet: {local_parquet} ({local_parquet.stat().st_size:,} bytes)")
    print(f"  JSON:    {local_json} ({local_json.stat().st_size:,} bytes)")

    try:
        MIRROR_DIR.mkdir(parents=True, exist_ok=True)
        mirror_parquet = MIRROR_DIR / "finora_independent_eval_v1.parquet"
        mirror_json = MIRROR_DIR / "finora_independent_eval_v1.json"
        df.to_parquet(mirror_parquet, index=False)
        with open(mirror_json, "w", encoding="utf-8") as f:
            json.dump(records, f, indent=2)
        print(f"Mirrored to: {MIRROR_DIR}")
    except Exception as e:
        print(f"Note: Could not mirror to D: drive ({e})")


if __name__ == "__main__":
    main()
