"""
FINORA Curated Multi-Region Financial Merchant Catalog
Provides canonical metadata, realistic amount distributions, payment rails,
categories, and subcategories for synthetic transaction generation and normalization.
Includes comprehensive coverage for retail, banking, utilities, services, and agriculture.
"""

from dataclasses import dataclass
from typing import List, Dict, Any, Tuple

@dataclass(frozen=True)
class MerchantSpec:
    name: str
    aliases: Tuple[str, ...]
    category: str
    subcategory: str
    region: str  # "IN", "US", "GLOBAL"
    rails: Tuple[str, ...]
    min_amount: float
    max_amount: float
    typical_amount: float
    is_recurring: bool = False

# --- COMPREHENSIVE AGRICULTURAL MERCHANTS & ENTITIES (12 SUB-DOMAINS) ---
AGRICULTURE_MERCHANTS: List[Dict[str, Any]] = [
    # 1. Seeds & Planting Material
    {"name": "Mahyco Hybrid Seeds", "aliases": ("MAHYCO SEED DISTRIBUTOR", "MAHYCO SEEDS DEALER", "UPI/MAHYCO/SEEDS"), "category": "Agriculture", "subcategory": "Seeds & Fertilizers", "region": "IN", "min": 850.0, "max": 9500.0, "typ": 3200.0},
    {"name": "Kaveri Seed Company", "aliases": ("KAVERI SEEDS HYBRID", "KAVERI SEED STORE", "KAVERI SEEDS DEALER"), "category": "Agriculture", "subcategory": "Seeds & Fertilizers", "region": "IN", "min": 650.0, "max": 8200.0, "typ": 2800.0},
    {"name": "Rasi Seeds", "aliases": ("RASI HYBRID SEEDS", "RASI SEED AGENCY", "RASI COTTON SEEDS"), "category": "Agriculture", "subcategory": "Seeds & Fertilizers", "region": "IN", "min": 950.0, "max": 12000.0, "typ": 4500.0},
    {"name": "Syngenta India Seeds", "aliases": ("SYNGENTA VEGETABLE SEEDS", "SYNGENTA HYBRID STORE", "SYNGENTA AGRO SEEDS"), "category": "Agriculture", "subcategory": "Seeds & Fertilizers", "region": "IN", "min": 1200.0, "max": 14000.0, "typ": 5200.0},
    {"name": "Bayer CropScience Seeds", "aliases": ("BAYER ARIZE HYBRID PADDY", "BAYER SEED AGENCY", "BAYER CROP SEEDS"), "category": "Agriculture", "subcategory": "Seeds & Fertilizers", "region": "IN", "min": 1100.0, "max": 13500.0, "typ": 4800.0},
    {"name": "Nuziveedu Seeds", "aliases": ("NUZIVEEDU SEEDS LTD", "NUZIVEEDU COTTON SEEDS", "NSL SEEDS BHANDAR"), "category": "Agriculture", "subcategory": "Seeds & Fertilizers", "region": "IN", "min": 800.0, "max": 11500.0, "typ": 3900.0},
    {"name": "Advanta Seeds", "aliases": ("ADVANTA GOLDEN SEEDS", "ADVANTA CORN HYBRID", "ADVANTA SEEDS STORE"), "category": "Agriculture", "subcategory": "Seeds & Fertilizers", "region": "IN", "min": 900.0, "max": 9800.0, "typ": 3600.0},
    {"name": "Pioneer Hi-Bred Seeds", "aliases": ("PIONEER HYBRID CORN", "CORTEVA PIONEER SEEDS", "PIONEER SEED AGRO"), "category": "Agriculture", "subcategory": "Seeds & Fertilizers", "region": "IN", "min": 1400.0, "max": 16000.0, "typ": 5800.0},
    {"name": "Ankur Seeds", "aliases": ("ANKUR SEEDS BHANDAR", "ANKUR HYBRID AGENCY", "ANKUR AGRI SEEDS"), "category": "Agriculture", "subcategory": "Seeds & Fertilizers", "region": "IN", "min": 750.0, "max": 8500.0, "typ": 2900.0},
    {"name": "National Seeds Corporation NSC", "aliases": ("NSC CERTIFIED SEEDS", "GOVT SEED DEPOT NSC", "NSC KISAN BHANDAR"), "category": "Agriculture", "subcategory": "Seeds & Fertilizers", "region": "IN", "min": 500.0, "max": 7500.0, "typ": 2400.0},

    # 2. Fertilizers & Plant Nutrition
    {"name": "IFFCO Kisan Seva Kendra", "aliases": ("IFFCO FERTILIZER DEPOT", "IFFCO UREA & DAP", "IFFCO KSK RETAIL"), "category": "Agriculture", "subcategory": "Seeds & Fertilizers", "region": "IN", "min": 1500.0, "max": 24000.0, "typ": 8500.0},
    {"name": "KRIBHCO Agro Center", "aliases": ("KRIBHCO FERTILIZERS", "KRIBHCO UREA DEPOT", "KRIBHCO COOP SOCIETY"), "category": "Agriculture", "subcategory": "Seeds & Fertilizers", "region": "IN", "min": 1200.0, "max": 22000.0, "typ": 7800.0},
    {"name": "Coromandel International", "aliases": ("COROMANDEL GROMOR CENTER", "GROMOR FERTILIZERS", "COROMANDEL AGRO STORE"), "category": "Agriculture", "subcategory": "Seeds & Fertilizers", "region": "IN", "min": 1800.0, "max": 28000.0, "typ": 9500.0},
    {"name": "Chambal Fertilisers", "aliases": ("CHAMBAL UTTAM UREA", "UTTAM DAP FERTILIZERS", "CHAMBAL AGRO DEPOT"), "category": "Agriculture", "subcategory": "Seeds & Fertilizers", "region": "IN", "min": 1400.0, "max": 21000.0, "typ": 7200.0},
    {"name": "National Fertilizers NFL", "aliases": ("NFL KISAN SUVIDHA KENDRA", "NFL UREA DEPOT", "NFL AGRO RETAIL"), "category": "Agriculture", "subcategory": "Seeds & Fertilizers", "region": "IN", "min": 1100.0, "max": 19000.0, "typ": 6800.0},
    {"name": "Deepak Fertilisers Mahadhan", "aliases": ("MAHADHAN AGRO TECH", "DEEPAK MAHADHAN FERTILIZER", "MAHADHAN CROP NUTRITION"), "category": "Agriculture", "subcategory": "Seeds & Fertilizers", "region": "IN", "min": 1600.0, "max": 26000.0, "typ": 8800.0},
    {"name": "Zuari Agro Chemicals", "aliases": ("ZUARI JAI KISAAN", "JAI KISAAN FERTILIZERS", "ZUARI AGRO DEPOT"), "category": "Agriculture", "subcategory": "Seeds & Fertilizers", "region": "IN", "min": 1300.0, "max": 20000.0, "typ": 7400.0},
    {"name": "Gujarat State Fertilizers GSFC", "aliases": ("GSFC AGRO DEPOT", "SARDAR UREA GSFC", "GSFC KISAN SEVA"), "category": "Agriculture", "subcategory": "Seeds & Fertilizers", "region": "IN", "min": 1500.0, "max": 23000.0, "typ": 8100.0},
    {"name": "Paradeep Phosphates", "aliases": ("PPL NAVRATNA DAP", "PARADEEP PHOSPHATES AGRO", "NAVRATNA FERTILIZER"), "category": "Agriculture", "subcategory": "Seeds & Fertilizers", "region": "IN", "min": 1400.0, "max": 22000.0, "typ": 7900.0},
    {"name": "Rashtriya Chemicals RCF", "aliases": ("RCF UJJWALA UREA", "RCF AGRO DEPOT", "RCF SUFALA FERTILIZER"), "category": "Agriculture", "subcategory": "Seeds & Fertilizers", "region": "IN", "min": 1200.0, "max": 18000.0, "typ": 6500.0},

    # 3. Pesticides & Crop Protection
    {"name": "UPL Crop Protection", "aliases": ("UPL LIMITED AGRO", "UPL PESTICIDE STORE", "UPL KISAN CARE"), "category": "Agriculture", "subcategory": "Seeds & Fertilizers", "region": "IN", "min": 850.0, "max": 14500.0, "typ": 3800.0},
    {"name": "Bayer CropScience Protection", "aliases": ("BAYER CROP PESTICIDES", "BAYER CONFIDOR AGRO", "BAYER NATIVO STORE"), "category": "Agriculture", "subcategory": "Seeds & Fertilizers", "region": "IN", "min": 950.0, "max": 16000.0, "typ": 4200.0},
    {"name": "Rallis India Tata", "aliases": ("RALLIS TATA AGRO", "RALLIS CROP PROTECTION", "TATA RALLIS AGROCARE"), "category": "Agriculture", "subcategory": "Seeds & Fertilizers", "region": "IN", "min": 750.0, "max": 12500.0, "typ": 3400.0},
    {"name": "Dhanuka Agritech", "aliases": ("DHANUKA PEST CONTROL", "DHANUKA AGRO PROTECTION", "DHANUKA KISAN MITRA"), "category": "Agriculture", "subcategory": "Seeds & Fertilizers", "region": "IN", "min": 650.0, "max": 11000.0, "typ": 2900.0},
    {"name": "PI Industries Agro", "aliases": ("PI INDUSTRIES AGROCARE", "PI CROP SOLUTIONS", "PI NOMINEE GOLD STORE"), "category": "Agriculture", "subcategory": "Seeds & Fertilizers", "region": "IN", "min": 900.0, "max": 15000.0, "typ": 4100.0},
    {"name": "Insecticides India Limited", "aliases": ("TRACTOR BRAND PESTICIDES", "INSECTICIDES INDIA STORE", "IIL CROP CARE"), "category": "Agriculture", "subcategory": "Seeds & Fertilizers", "region": "IN", "min": 550.0, "max": 9500.0, "typ": 2600.0},
    {"name": "Sumitomo Chemical Agro", "aliases": ("SUMITOMO AGRO CHEMICALS", "SUMITOMO CROP SCIENCE", "SUMITOMO AGRO STORE"), "category": "Agriculture", "subcategory": "Seeds & Fertilizers", "region": "IN", "min": 850.0, "max": 13500.0, "typ": 3700.0},

    # 4. Irrigation, Borewells & Drip Systems
    {"name": "Jain Irrigation Systems", "aliases": ("JAIN DRIP SYSTEMS", "JAIN IRRIGATION DRIP", "JAIN PIPES AGRO"), "category": "Agriculture", "subcategory": "Irrigation & Water", "region": "IN", "min": 1800.0, "max": 35000.0, "typ": 8500.0},
    {"name": "Netafim India Drip", "aliases": ("NETAFIM AGRO DRIP", "NETAFIM MICRO IRRIGATION", "NETAFIM DRIP STORE"), "category": "Agriculture", "subcategory": "Irrigation & Water", "region": "IN", "min": 2200.0, "max": 42000.0, "typ": 11000.0},
    {"name": "Finolex Agro Pipes", "aliases": ("FINOLEX AGRI PIPES", "FINOLEX DRIP & CASING", "FINOLEX PLASTICS AGRO"), "category": "Agriculture", "subcategory": "Irrigation & Water", "region": "IN", "min": 1200.0, "max": 18500.0, "typ": 5400.0},
    {"name": "Kirloskar Pumpset Service", "aliases": ("KIRLOSKAR AGRI PUMP", "KIRLOSKAR BOREWELL MOTOR", "KIRLOSKAR DIESEL ENGINE"), "category": "Agriculture", "subcategory": "Irrigation & Water", "region": "IN", "min": 2500.0, "max": 28000.0, "typ": 9200.0},
    {"name": "CRI Pumps Agro Service", "aliases": ("CRI SUBMERSIBLE PUMP", "CRI AGRO PUMPS STORE", "CRI BOREWELL SERVICE"), "category": "Agriculture", "subcategory": "Irrigation & Water", "region": "IN", "min": 2100.0, "max": 24000.0, "typ": 8100.0},
    {"name": "Canal Irrigation Water Dept", "aliases": ("CANAL WATER RESOURCES DEPT", "CANAL IRRIGATION CESS", "WATER RESOURCES TARIFF"), "category": "Agriculture", "subcategory": "Irrigation & Water", "region": "IN", "min": 850.0, "max": 6500.0, "typ": 2400.0},
    {"name": "Shakti Solar Pumps", "aliases": ("SHAKTI SOLAR AGRI PUMP", "SHAKTI PUMPS SERVICE", "SHAKTI SOLAR KISAN"), "category": "Agriculture", "subcategory": "Irrigation & Water", "region": "IN", "min": 4500.0, "max": 48000.0, "typ": 14000.0},

    # 5. Tractor Spares, Machinery & Equipment Repair
    {"name": "Mahindra Tractor Workshop", "aliases": ("MAHINDRA AGRI SERVICE", "MAHINDRA TRACTOR SPARES", "MAHINDRA SAMRIDDHI"), "category": "Agriculture", "subcategory": "Farm Equipment & Fuel", "region": "IN", "min": 850.0, "max": 18500.0, "typ": 4200.0},
    {"name": "John Deere Agro Service", "aliases": ("JOHN DEERE TRACTOR CARE", "JOHN DEERE SPARES STORE", "JOHN DEERE WORKSHOP"), "category": "Agriculture", "subcategory": "Farm Equipment & Fuel", "region": "IN", "min": 1400.0, "max": 24000.0, "typ": 6500.0},
    {"name": "Swaraj Tractor Service", "aliases": ("SWARAJ TRACTOR WORKSHOP", "SWARAJ SPARES & REPAIR", "SWARAJ AGRI SPARES"), "category": "Agriculture", "subcategory": "Farm Equipment & Fuel", "region": "IN", "min": 750.0, "max": 16000.0, "typ": 3800.0},
    {"name": "Sonalika International Workshop", "aliases": ("SONALIKA TRACTOR SPARES", "SONALIKA AGRI CARE", "SONALIKA WORKSHOP"), "category": "Agriculture", "subcategory": "Farm Equipment & Fuel", "region": "IN", "min": 800.0, "max": 15000.0, "typ": 3600.0},
    {"name": "Escorts Kubota Farmtrac", "aliases": ("FARMTRAC TRACTOR REPAIR", "ESCORTS AGRI SPARES", "POWERTAC SERVICE STN"), "category": "Agriculture", "subcategory": "Farm Equipment & Fuel", "region": "IN", "min": 900.0, "max": 17000.0, "typ": 4100.0},
    {"name": "TAFE Massey Ferguson Spares", "aliases": ("MASSEY FERGUSON WORKSHOP", "TAFE TRACTOR SPARES", "TAFE AGRI CARE"), "category": "Agriculture", "subcategory": "Farm Equipment & Fuel", "region": "IN", "min": 850.0, "max": 16500.0, "typ": 3900.0},
    {"name": "Local Harvester & Rotavator Workshop", "aliases": ("ROTAVATOR BLADES WORKSHOP", "THRESHER REPAIR & V-BELT", "HARVESTER BLADE REPAIR"), "category": "Agriculture", "subcategory": "Farm Equipment & Fuel", "region": "IN", "min": 650.0, "max": 12500.0, "typ": 2800.0},

    # 6. Tractor Diesel & Agro Fuel
    {"name": "IOCL Kisan Seva Kendra Diesel", "aliases": ("IOCL TRACTOR DIESEL PUMP", "IOCL KSK DIESEL STN", "INDIAN OIL AGRO PUMP"), "category": "Agriculture", "subcategory": "Farm Equipment & Fuel", "region": "IN", "min": 1500.0, "max": 16000.0, "typ": 4800.0},
    {"name": "BPCL Rural Agro Diesel Pump", "aliases": ("BPCL TRACTOR DIESEL", "BPCL RURAL HIGHWAY FUEL", "BHARAT PETROLEUM KISAN"), "category": "Agriculture", "subcategory": "Farm Equipment & Fuel", "region": "IN", "min": 1400.0, "max": 15000.0, "typ": 4500.0},
    {"name": "HPCL Agro Fuel Station", "aliases": ("HPCL KISAN FUEL PUMP", "HP TRACTOR DIESEL STN", "HINDUSTAN PETROLEUM AGRO"), "category": "Agriculture", "subcategory": "Farm Equipment & Fuel", "region": "IN", "min": 1400.0, "max": 15500.0, "typ": 4600.0},
    {"name": "Nayara Energy Rural Pump", "aliases": ("NAYARA TRACTOR DIESEL", "NAYARA RURAL OUTLET", "NAYARA AGRO FUEL"), "category": "Agriculture", "subcategory": "Farm Equipment & Fuel", "region": "IN", "min": 1200.0, "max": 14000.0, "typ": 4200.0},

    # 7. Agricultural Labor Payments
    {"name": "Casual Harvesting Crew Labour", "aliases": ("HARVESTING LABOUR CASH WAGE", "WHEAT HARVESTING CREW WAGE", "PADDY HARVEST LABOUR WAGE"), "category": "Agriculture", "subcategory": "Agricultural Labour", "region": "IN", "min": 800.0, "max": 8500.0, "typ": 2800.0},
    {"name": "Paddy Transplantation Labour", "aliases": ("PADDY SOWING LABOUR WAGE", "TRANSPLANTATION CREW CASH", "RICE TRANSPLANT LABOUR"), "category": "Agriculture", "subcategory": "Agricultural Labour", "region": "IN", "min": 1200.0, "max": 9500.0, "typ": 3400.0},
    {"name": "Cotton Picking Daily Labour", "aliases": ("COTTON PICKING CASH WAGE", "COTTON HARVEST LABOUR GANG", "KAPAS CHUNAI LABOUR WAGE"), "category": "Agriculture", "subcategory": "Agricultural Labour", "region": "IN", "min": 900.0, "max": 7500.0, "typ": 2500.0},
    {"name": "Tractor Driver Daily Bata", "aliases": ("TRACTOR DRIVER DAY WAGE", "PLOUGHING DRIVER BATA CASH", "FIELD DRIVER DAILY WAGE"), "category": "Agriculture", "subcategory": "Agricultural Labour", "region": "IN", "min": 600.0, "max": 3500.0, "typ": 1200.0},

    # 8. Dairy & Livestock Supplies
    {"name": "Amul Village Milk Cooperative", "aliases": ("AMUL DAIRY CHILLING CENTER", "AMUL VILLAGE MILK SOC", "AMUL BULK MILK COOLER"), "category": "Agriculture", "subcategory": "Dairy & Livestock Supplies", "region": "IN", "min": 450.0, "max": 12000.0, "typ": 3200.0},
    {"name": "Mother Dairy Chilling Center", "aliases": ("MOTHER DAIRY COLLECTION", "MOTHER DAIRY VILLAGE UNIT", "MOTHER DAIRY BMC POINT"), "category": "Agriculture", "subcategory": "Dairy & Livestock Supplies", "region": "IN", "min": 500.0, "max": 11500.0, "typ": 3100.0},
    {"name": "Nandini Milk Producer Union", "aliases": ("KMF NANDINI DAIRY SOC", "NANDINI MILK COLLECTION", "NANDINI DAIRY COOP"), "category": "Agriculture", "subcategory": "Dairy & Livestock Supplies", "region": "IN", "min": 400.0, "max": 10500.0, "typ": 2800.0},
    {"name": "Godrej Agrovet Cattle Feed", "aliases": ("GODREJ CATTLE FEED DEPOT", "MILK MORE CATTLE FEED", "GODREJ PASHU AAHAR"), "category": "Agriculture", "subcategory": "Dairy & Livestock Supplies", "region": "IN", "min": 1200.0, "max": 14500.0, "typ": 4200.0},
    {"name": "Kapila Pashu Aahar Depot", "aliases": ("KAPILA CATTLE FEED STORE", "KAPILA FEED DISTRIBUTOR", "KAPILA AGRO NUTRITION"), "category": "Agriculture", "subcategory": "Dairy & Livestock Supplies", "region": "IN", "min": 950.0, "max": 12500.0, "typ": 3600.0},

    # 9. Produce Markets & APMC Mandis (Crop Sales & Cess)
    {"name": "APMC Azadpur Mandi", "aliases": ("APMC AZADPUR DELHI LOT", "AZADPUR MANDI COMMISSION", "AZADPUR GRAIN TRADERS"), "category": "Agriculture", "subcategory": "Agricultural Crop Sales", "region": "IN", "min": 15000.0, "max": 180000.0, "typ": 65000.0},
    {"name": "APMC Lasalgaon Onion Mandi", "aliases": ("LASALGAON ONION AUCTION", "LASALGAON MANDI CESS", "LASALGAON TRADERS ASSOC"), "category": "Agriculture", "subcategory": "Agricultural Crop Sales", "region": "IN", "min": 8500.0, "max": 120000.0, "typ": 45000.0},
    {"name": "APMC Guntur Chilli Yard", "aliases": ("GUNTUR MIRCHI MANDI LOT", "GUNTUR CHILLI AUCTION", "APMC GUNTUR COMMISSION"), "category": "Agriculture", "subcategory": "Agricultural Crop Sales", "region": "IN", "min": 12000.0, "max": 150000.0, "typ": 55000.0},
    {"name": "APMC Khanna Grain Mandi", "aliases": ("KHANNA WHEAT AUCTION LOT", "KHANNA GRAIN TRADER", "APMC KHANNA COMMISSION"), "category": "Agriculture", "subcategory": "Agricultural Crop Sales", "region": "IN", "min": 25000.0, "max": 195000.0, "typ": 78000.0},
    {"name": "APMC Unjha Cumin Mandi", "aliases": ("UNJHA SPICES AUCTION", "UNJHA JEERA TRADERS LOT", "APMC UNJHA CESS"), "category": "Agriculture", "subcategory": "Agricultural Crop Sales", "region": "IN", "min": 18000.0, "max": 160000.0, "typ": 62000.0},
    {"name": "APMC Indore Grain Mandi", "aliases": ("INDORE SOYBEAN MANDI LOT", "APMC INDORE GRAIN YARD", "INDORE AGRO AUCTION"), "category": "Agriculture", "subcategory": "Agricultural Crop Sales", "region": "IN", "min": 14000.0, "max": 140000.0, "typ": 52000.0},

    # 10. Warehousing & Storage
    {"name": "Central Warehousing Corp CWC", "aliases": ("CWC AGRO WAREHOUSE DEPOT", "CWC GRAIN STORAGE GODOWN", "CWC WAREHOUSE RENT"), "category": "Agriculture", "subcategory": "Warehousing & Supplies", "region": "IN", "min": 1200.0, "max": 18500.0, "typ": 4500.0},
    {"name": "State Warehousing Corp SWC", "aliases": ("SWC AGRI GODOWN CHARGES", "STATE WAREHOUSE STORAGE", "SWC BHANDARAN CESS"), "category": "Agriculture", "subcategory": "Warehousing & Supplies", "region": "IN", "min": 950.0, "max": 15000.0, "typ": 3800.0},
    {"name": "Kisan Multi-Crop Cold Storage", "aliases": ("POTATO COLD STORAGE DEPOT", "KISAN COLD STORE CHARGES", "APPLE COLD STORAGE SHED"), "category": "Agriculture", "subcategory": "Warehousing & Supplies", "region": "IN", "min": 1800.0, "max": 25000.0, "typ": 6800.0},

    # 11. Transport & Haulage
    {"name": "Tractor Trolley Mandi Haulage", "aliases": ("PRODUCE TROLLEY FREIGHT", "MANDI HAULAGE CHARGES", "GRAIN TROLLEY TRANSPORT"), "category": "Agriculture", "subcategory": "Warehousing & Supplies", "region": "IN", "min": 650.0, "max": 4800.0, "typ": 1800.0},
    {"name": "Bolero Maxi Truck Agro Freight", "aliases": ("VEGETABLE TEMPO FREIGHT", "MAXI TRUCK MANDI HIRE", "AGRO PRODUCE LOGISTICS"), "category": "Agriculture", "subcategory": "Warehousing & Supplies", "region": "IN", "min": 900.0, "max": 6500.0, "typ": 2400.0},

    # 12. Farm Supplies & Packaging
    {"name": "Silpaulin Agro Tarpaulin Depot", "aliases": ("SILPAULIN SHEETS STORE", "AGRO TARP SHED COVER", "TARP SHEETS FOR GRAIN"), "category": "Agriculture", "subcategory": "Warehousing & Supplies", "region": "IN", "min": 850.0, "max": 5500.0, "typ": 2100.0},
    {"name": "Aspee Agro Spray Pumps", "aliases": ("ASPEE BATTERY SPRAY PUMP", "ASPEE SPRAY NOZZLES MART", "KNAPSACK SPRAY PUMP STORE"), "category": "Agriculture", "subcategory": "Warehousing & Supplies", "region": "IN", "min": 1200.0, "max": 7500.0, "typ": 2800.0},
    {"name": "Supreme Plastic Harvest Crates", "aliases": ("TOMATO CRATES SUPPLIER", "VEGETABLE PLASTIC CRATES", "FRUIT HARVEST CRATES MART"), "category": "Agriculture", "subcategory": "Warehousing & Supplies", "region": "IN", "min": 750.0, "max": 6200.0, "typ": 2200.0},
    {"name": "Gunny Bags & Jute Sacks Depot", "aliases": ("JUTE SACKS BAGGING MART", "GRAIN GUNNY BAGS STORE", "WHEAT PACKING JUTE BAGS"), "category": "Agriculture", "subcategory": "Warehousing & Supplies", "region": "IN", "min": 500.0, "max": 4800.0, "typ": 1600.0}
]

# --- RETAIL & GENERAL MERCHANTS CATALOG ---
GENERAL_MERCHANT_CATALOG = [
    # --- GROCERIES ---
    {"name": "Whole Foods Market", "aliases": ("WHOLEFDS", "WFM MKT", "WHOLE FOODS #102"), "category": "Groceries", "subcategory": "Organic & Specialty Markets", "region": "US", "min": 25.0, "max": 280.0, "typ": 85.0},
    {"name": "Trader Joe's", "aliases": ("TRADER JOE", "TJ GROCERY", "TRADER JOES #44"), "category": "Groceries", "subcategory": "Supermarkets", "region": "US", "min": 15.0, "max": 160.0, "typ": 55.0},
    {"name": "Safeway", "aliases": ("SAFEWAY STORE", "SWY #1842", "SAFEWAY GROC"), "category": "Groceries", "subcategory": "Supermarkets", "region": "US", "min": 20.0, "max": 220.0, "typ": 72.0},
    {"name": "Blinkit", "aliases": ("BLINKIT INSTA", "GROFERS BLINKIT", "UPI/BLINKIT/QUICK"), "category": "Groceries", "subcategory": "Supermarkets", "region": "IN", "min": 5.0, "max": 80.0, "typ": 22.0},
    {"name": "Zepto", "aliases": ("ZEPTO GROCERY", "KIRANA CART ZEPTO", "UPI/ZEPTO/PAY"), "category": "Groceries", "subcategory": "Supermarkets", "region": "IN", "min": 4.0, "max": 75.0, "typ": 18.0},
    {"name": "BigBasket", "aliases": ("BIGBASKET INNOV", "BB DAILY", "SUPERMARKET GROCERY"), "category": "Groceries", "subcategory": "Supermarkets", "region": "IN", "min": 15.0, "max": 140.0, "typ": 48.0},
    {"name": "DMart", "aliases": ("DMART AVENUE", "D-MART SUPER", "AVENUE SUPERMARTS"), "category": "Groceries", "subcategory": "Pantry & Wholesale", "region": "IN", "min": 25.0, "max": 250.0, "typ": 95.0},
    {"name": "Costco Wholesale", "aliases": ("COSTCO WHSE", "COSTCO GAS", "COSTCO #481"), "category": "Groceries", "subcategory": "Pantry & Wholesale", "region": "US", "min": 50.0, "max": 450.0, "typ": 185.0},
    {"name": "Kroger", "aliases": ("KROGER #291", "KROGER GROCERY", "THE KROGER CO"), "category": "Groceries", "subcategory": "Supermarkets", "region": "US", "min": 20.0, "max": 210.0, "typ": 65.0},
    {"name": "Reliance Fresh", "aliases": ("RELIANCE RETAIL", "RELIANCE FRESH", "JIO MART GROC"), "category": "Groceries", "subcategory": "Supermarkets", "region": "IN", "min": 10.0, "max": 120.0, "typ": 35.0},

    # --- FOOD & DINING ---
    {"name": "Swiggy", "aliases": ("SWIGGY FOOD", "BUNDL TECH SWIGGY", "UPI/SWIGGY/PAY"), "category": "Food & Dining", "subcategory": "Food Delivery", "region": "IN", "min": 6.0, "max": 65.0, "typ": 18.0},
    {"name": "Zomato", "aliases": ("ZOMATO ORDER", "ZOMATO RESTAURANT", "UPI/ZOMATO/ORDER"), "category": "Food & Dining", "subcategory": "Food Delivery", "region": "IN", "min": 6.0, "max": 70.0, "typ": 20.0},
    {"name": "DoorDash", "aliases": ("DOORDASH TRIP", "DOORDASH RESTAURANT", "DD DELIVERY"), "category": "Food & Dining", "subcategory": "Food Delivery", "region": "US", "min": 15.0, "max": 110.0, "typ": 38.0},
    {"name": "Uber Eats", "aliases": ("UBER EATS PENDING", "UBER* EATS", "UBER EATS REST"), "category": "Food & Dining", "subcategory": "Food Delivery", "region": "GLOBAL", "min": 14.0, "max": 95.0, "typ": 34.0},
    {"name": "Blue Bottle Coffee", "aliases": ("BLUE BOTTLE", "BLUE BOTTLE HAYES", "BLUE BOTTLE CAFE"), "category": "Food & Dining", "subcategory": "Cafes & Coffee Shops", "region": "US", "min": 5.0, "max": 28.0, "typ": 12.0},
    {"name": "Starbucks", "aliases": ("STARBUCKS STORE", "SBUX CARD RELOAD", "STARBUCKS #1948"), "category": "Food & Dining", "subcategory": "Cafes & Coffee Shops", "region": "GLOBAL", "min": 4.5, "max": 35.0, "typ": 9.5},
    {"name": "Sweetgreen", "aliases": ("SWEETGREEN SOMA", "SWEETGREEN SALAD", "SG RESTAURANT"), "category": "Food & Dining", "subcategory": "Restaurants & Dining Out", "region": "US", "min": 13.0, "max": 42.0, "typ": 21.0},
    {"name": "Chipotle Mexican Grill", "aliases": ("CHIPOTLE #201", "CHIPOTLE ONLINE", "CHIPOTLE BURRITO"), "category": "Food & Dining", "subcategory": "Fast Food", "region": "US", "min": 11.0, "max": 38.0, "typ": 17.5},
    {"name": "Third Wave Coffee", "aliases": ("THIRD WAVE ROAST", "TWC CAFE", "THIRD WAVE COFFEE ROASTERS"), "category": "Food & Dining", "subcategory": "Cafes & Coffee Shops", "region": "IN", "min": 4.0, "max": 25.0, "typ": 8.0},
    {"name": "McDonald's", "aliases": ("MCDONALDS REST", "MCD #4019", "MCDONALD'S CORP"), "category": "Food & Dining", "subcategory": "Fast Food", "region": "GLOBAL", "min": 5.0, "max": 35.0, "typ": 14.0},

    # --- TRANSPORTATION ---
    {"name": "Uber", "aliases": ("UBER TRIP", "UBER RIDE", "UBER BV HELP.UBER"), "category": "Transportation", "subcategory": "Rideshare & Taxis", "region": "GLOBAL", "min": 8.0, "max": 120.0, "typ": 26.0},
    {"name": "Lyft", "aliases": ("LYFT RIDE", "LYFT *RIDE MON", "LYFT INC"), "category": "Transportation", "subcategory": "Rideshare & Taxis", "region": "US", "min": 9.0, "max": 115.0, "typ": 24.0},
    {"name": "Ola Cabs", "aliases": ("ANI TECH OLA", "OLA CABS RIDE", "UPI/OLA/TRIP"), "category": "Transportation", "subcategory": "Rideshare & Taxis", "region": "IN", "min": 3.0, "max": 45.0, "typ": 11.0},
    {"name": "Rapido", "aliases": ("ROPPEN TRANS RAPIDO", "RAPIDO BIKE", "UPI/RAPIDO/RIDE"), "category": "Transportation", "subcategory": "Rideshare & Taxis", "region": "IN", "min": 1.5, "max": 18.0, "typ": 4.5},
    {"name": "IRCTC", "aliases": ("IRCTC RAILWAY TKT", "IRCTC E-TICKETING", "INDIAN RAILWAYS IRCTC"), "category": "Transportation", "subcategory": "Flights & Trains", "region": "IN", "min": 10.0, "max": 180.0, "typ": 42.0},
    {"name": "Chevron", "aliases": ("CHEVRON GAS", "CHEVRON #0092", "CHEVRON SERVICE STN"), "category": "Transportation", "subcategory": "Fuel & Gas Stations", "region": "US", "min": 25.0, "max": 110.0, "typ": 52.0},
    {"name": "Indian Oil Petrol", "aliases": ("IOCL PETROL PUMP", "INDIAN OIL FUEL", "IOCL STN"), "category": "Transportation", "subcategory": "Fuel & Gas Stations", "region": "IN", "min": 10.0, "max": 80.0, "typ": 35.0},
    {"name": "Delta Air Lines", "aliases": ("DELTA AIR", "DELTA AIRLINES TKT", "DAL AIRLINE 006"), "category": "Transportation", "subcategory": "Flights & Trains", "region": "GLOBAL", "min": 120.0, "max": 1400.0, "typ": 420.0},

    # --- SHOPPING ---
    {"name": "Amazon", "aliases": ("AMAZON MKTPLACE", "AMZN MKTP US", "AMZN DIGITAL", "AMAZON.COM*"), "category": "Shopping", "subcategory": "Online E-Commerce", "region": "GLOBAL", "min": 10.0, "max": 650.0, "typ": 65.0},
    {"name": "Flipkart", "aliases": ("FLIPKART INTERNET", "FLIPKART ORDER", "UPI/FLIPKART/PAY"), "category": "Shopping", "subcategory": "Online E-Commerce", "region": "IN", "min": 12.0, "max": 580.0, "typ": 52.0},
    {"name": "Apple Store", "aliases": ("APPLE RETAIL STORE", "APPLE.COM/BILL", "APPLE PARK VISITOR"), "category": "Shopping", "subcategory": "Electronics & Gadgets", "region": "GLOBAL", "min": 30.0, "max": 2400.0, "typ": 450.0},
    {"name": "Target", "aliases": ("TARGET STORE", "TARGET.COM T-", "TARGET #0821"), "category": "Shopping", "subcategory": "General Retail", "region": "US", "min": 15.0, "max": 260.0, "typ": 68.0},
    {"name": "Zara", "aliases": ("ZARA CLOTHING", "ITX ZARA USA", "ZARA RETAIL"), "category": "Shopping", "subcategory": "Clothing & Apparel", "region": "GLOBAL", "min": 35.0, "max": 380.0, "typ": 110.0},
    {"name": "Myntra", "aliases": ("MYNTRA DESIGNS", "MYNTRA FASHION", "UPI/MYNTRA/ORDER"), "category": "Shopping", "subcategory": "Clothing & Apparel", "region": "IN", "min": 15.0, "max": 220.0, "typ": 45.0},
    {"name": "Best Buy", "aliases": ("BEST BUY MHT", "BEST BUY #109", "BESTBUY.COM"), "category": "Shopping", "subcategory": "Electronics & Gadgets", "region": "US", "min": 25.0, "max": 1200.0, "typ": 160.0},
    {"name": "Nike", "aliases": ("NIKE RETAIL", "NIKE.COM", "NIKE DIRECT"), "category": "Shopping", "subcategory": "Clothing & Apparel", "region": "GLOBAL", "min": 45.0, "max": 320.0, "typ": 130.0},

    # --- SOFTWARE & SUBSCRIPTIONS ---
    {"name": "Amazon Web Services", "aliases": ("AWS CLOUD", "AWS.AMAZON.COM", "AMAZON WEB SERVICES"), "category": "Software & Subscriptions", "subcategory": "Cloud Infrastructure", "region": "GLOBAL", "min": 20.0, "max": 3500.0, "typ": 148.0, "is_recurring": True},
    {"name": "Google Cloud", "aliases": ("GCP CLOUD BILLING", "GOOGLE *CLOUD", "GOOGLE CLOUD PLATFORM"), "category": "Software & Subscriptions", "subcategory": "Cloud Infrastructure", "region": "GLOBAL", "min": 15.0, "max": 2800.0, "typ": 115.0, "is_recurring": True},
    {"name": "GitHub", "aliases": ("GITHUB INC", "GITHUB TEAM SUB", "GITHUB SPONSORS"), "category": "Software & Subscriptions", "subcategory": "Developer Tools & SaaS", "region": "GLOBAL", "min": 4.0, "max": 120.0, "typ": 21.0, "is_recurring": True},
    {"name": "OpenAI", "aliases": ("OPENAI CHATGPT SUB", "OPENAI *SUBSCRIPTION", "OPENAI LLC"), "category": "Software & Subscriptions", "subcategory": "AI & Productivity Tools", "region": "GLOBAL", "min": 20.0, "max": 200.0, "typ": 20.0, "is_recurring": True},
    {"name": "Netflix", "aliases": ("NETFLIX.COM", "NETFLIX ENTERTAINMENT", "NETFLIX MONTHLY"), "category": "Software & Subscriptions", "subcategory": "Streaming Media & Audio", "region": "GLOBAL", "min": 10.0, "max": 24.0, "typ": 19.99, "is_recurring": True},
    {"name": "Spotify", "aliases": ("SPOTIFY USA", "SPOTIFY PREMIUM", "SPOTIFY AB"), "category": "Software & Subscriptions", "subcategory": "Streaming Media & Audio", "region": "GLOBAL", "min": 9.99, "max": 19.99, "typ": 11.99, "is_recurring": True},

    # --- HEALTH & FITNESS ---
    {"name": "Equinox", "aliases": ("EQUINOX FITNESS", "EQUINOX HUDSON YDS", "EQUINOX CLUB"), "category": "Health & Fitness", "subcategory": "Gym & Fitness Clubs", "region": "US", "min": 260.0, "max": 360.0, "typ": 310.0, "is_recurring": True},
    {"name": "Cult.fit", "aliases": ("CULT FIT HEALTHCARE", "CUREFIT CULT", "CULT PASS SUB"), "category": "Health & Fitness", "subcategory": "Gym & Fitness Clubs", "region": "IN", "min": 35.0, "max": 250.0, "typ": 75.0, "is_recurring": True},
    {"name": "CVS Pharmacy", "aliases": ("CVS/PHARMACY #0921", "CVS STORE", "CVS HEALTHCARE"), "category": "Health & Fitness", "subcategory": "Pharmacy & Prescriptions", "region": "US", "min": 8.0, "max": 140.0, "typ": 34.0},
    {"name": "Apollo Pharmacy", "aliases": ("APOLLO HOSP PHARM", "APOLLO 247", "APOLLO HEALTHCO"), "category": "Health & Fitness", "subcategory": "Pharmacy & Prescriptions", "region": "IN", "min": 5.0, "max": 95.0, "typ": 24.0},
    {"name": "MedPlus", "aliases": ("MEDPLUS PHARMACY", "MEDPLUS CHEMISTS", "UPI/MEDPLUS/PAY"), "category": "Health & Fitness", "subcategory": "Pharmacy & Prescriptions", "region": "IN", "min": 4.0, "max": 85.0, "typ": 22.0},

    # --- UTILITIES ---
    {"name": "Verizon", "aliases": ("VERIZON WIRELESS", "VERIZON FIOS INTERNET", "VZW WEBPAY"), "category": "Utilities", "subcategory": "Internet & Broadband", "region": "US", "min": 65.0, "max": 240.0, "typ": 118.0, "is_recurring": True},
    {"name": "Airtel", "aliases": ("BHARTI AIRTEL BILL", "AIRTEL BROADBAND", "AIRTEL POSTPAID"), "category": "Utilities", "subcategory": "Internet & Broadband", "region": "IN", "min": 8.0, "max": 60.0, "typ": 22.0, "is_recurring": True},
    {"name": "Jio", "aliases": ("RELIANCE JIO FIBER", "JIO PREPAID", "JIO RECHARGE"), "category": "Utilities", "subcategory": "Internet & Broadband", "region": "IN", "min": 6.0, "max": 50.0, "typ": 18.0, "is_recurring": True},
    {"name": "Tata Power", "aliases": ("TATA POWER MUMBAI", "TATA POWER BILL", "TPDDL ELECTRIC"), "category": "Utilities", "subcategory": "Electricity & Power", "region": "IN", "min": 15.0, "max": 160.0, "typ": 55.0, "is_recurring": True},

    # --- HOUSING ---
    {"name": "AvalonBay Communities", "aliases": ("AVALON RESIDENCES", "AVALON PROPERTY RENT", "AVALONBAY RENT"), "category": "Housing", "subcategory": "Rent", "region": "US", "min": 1800.0, "max": 4800.0, "typ": 2850.0, "is_recurring": True},
    {"name": "Sobha Developers", "aliases": ("SOBHA MAINTENANCE", "SOBHA HOA RENT", "SOBHA LIMITED"), "category": "Housing", "subcategory": "Home Maintenance & Repairs", "region": "IN", "min": 40.0, "max": 350.0, "typ": 120.0, "is_recurring": True},

    # --- FINANCIAL SERVICES ---
    {"name": "Chase Card Payment", "aliases": ("CHASE CREDIT CRD AUTOPAY", "EPAY CHASE CARD", "JPMORGAN CHASE PAYMENT"), "category": "Financial Services", "subcategory": "Credit Card Payments", "region": "US", "min": 100.0, "max": 5000.0, "typ": 1450.0, "is_recurring": True},
    {"name": "HDFC Card Payment", "aliases": ("HDFC BANK CREDIT CARD", "AUTOPAY HDFC CARD", "HDFC CC PAYMENT"), "category": "Financial Services", "subcategory": "Credit Card Payments", "region": "IN", "min": 50.0, "max": 3500.0, "typ": 820.0, "is_recurring": True},
    {"name": "Zerodha", "aliases": ("ZERODHA BROKING", "ZERODHA FUND TRANS", "UPI/ZERODHA/FUNDS"), "category": "Financial Services", "subcategory": "Investment Transfers", "region": "IN", "min": 30.0, "max": 4500.0, "typ": 600.0},

    # --- EDUCATION ---
    {"name": "Coursera", "aliases": ("COURSERA ANNUAL SUB", "COURSERA INC COURSE", "COURSERA PLUS"), "category": "Education", "subcategory": "Courses & Certifications", "region": "GLOBAL", "min": 39.0, "max": 399.0, "typ": 59.0, "is_recurring": True},

    # --- INCOME ---
    {"name": "Corporate Payroll", "aliases": ("DIRECT DEP SALARY", "PAYROLL ADVICE CORP", "GUSTO PAYROLL DIRECT"), "category": "Income", "subcategory": "Salary & Wages", "region": "GLOBAL", "min": 2500.0, "max": 18000.0, "typ": 7200.0, "is_recurring": True},
    {"name": "Infosys Retainer", "aliases": ("INFOSYS LTD PAYROLL", "INFOSYS SALARY NEFT", "INFOSYS DIRECT DEP"), "category": "Income", "subcategory": "Salary & Wages", "region": "IN", "min": 1800.0, "max": 9000.0, "typ": 4200.0, "is_recurring": True}
]

# Combined Catalog
MERCHANT_CATALOG = GENERAL_MERCHANT_CATALOG + AGRICULTURE_MERCHANTS
