"""Static reference data for the Meadowvale Grocers supply chain demo.

Everything here is fictional. Town and region names are real UK places so maps work,
but the retailer, DCs, stores and suppliers are invented.
"""

RETAILER = "Meadowvale Grocers"

# ---------------------------------------------------------------- DCs
# safety_days_before / after: DC safety stock policy (days of cover). South DC moved to a
# lean policy on 2026-01-05 (the "South DC Inventory Reduction Programme").
DCS = [
    # id, name, town, region, lat, lon, safety_days, lean_safety_days_from_2026_01_05
    ("DC01", "North DC", "Doncaster", "North", 53.5228, -1.1285, 2.0, 2.0),
    ("DC02", "Midlands DC", "Daventry", "Midlands", 52.2565, -1.1625, 2.0, 2.0),
    ("DC03", "South DC", "Basingstoke", "South", 51.2665, -1.0924, 2.0, 0.5),
]
LEAN_POLICY_START = "2026-01-05"

# ---------------------------------------------------------------- Stores
# id, name, town, format, dc, lat, lon, sales area sq ft, opened
STORES = [
    ("ST01", "Leeds Kirkstall", "Leeds", "Large", "DC01", 53.8167, -1.6000, 52000, 2009),
    ("ST02", "Sheffield Meadowhall Rd", "Sheffield", "Large", "DC01", 53.4140, -1.4120, 48000, 2011),
    ("ST03", "Manchester Didsbury", "Manchester", "Large", "DC01", 53.4170, -2.2310, 50000, 2007),
    ("ST04", "Newcastle Gosforth", "Newcastle upon Tyne", "Large", "DC01", 55.0040, -1.6200, 45000, 2013),
    ("ST05", "York Clifton Moor", "York", "Metro", "DC01", 53.9900, -1.1100, 22000, 2015),
    ("ST06", "Liverpool Allerton", "Liverpool", "Metro", "DC01", 53.3790, -2.9050, 21000, 2016),
    ("ST07", "Hull Anlaby Road", "Hull", "Metro", "DC01", 53.7420, -0.3700, 20000, 2014),
    ("ST08", "Bradford City Express", "Bradford", "Express", "DC01", 53.7940, -1.7520, 3500, 2019),
    ("ST09", "Durham Market Express", "Durham", "Express", "DC01", 54.7760, -1.5750, 3200, 2020),
    ("ST10", "Preston Station Express", "Preston", "Express", "DC01", 53.7560, -2.7070, 3000, 2021),
    ("ST11", "Birmingham Selly Oak", "Birmingham", "Large", "DC02", 52.4370, -1.9380, 55000, 2008),
    ("ST12", "Nottingham Castle Marina", "Nottingham", "Large", "DC02", 52.9440, -1.1650, 49000, 2010),
    ("ST13", "Leicester Fosse Park", "Leicester", "Large", "DC02", 52.5960, -1.1790, 47000, 2012),
    ("ST14", "Milton Keynes Kingston", "Milton Keynes", "Large", "DC02", 52.0300, -0.7090, 51000, 2006),
    ("ST15", "Coventry Earlsdon", "Coventry", "Metro", "DC02", 52.3970, -1.5280, 21000, 2015),
    ("ST16", "Derby Pride Park", "Derby", "Metro", "DC02", 52.9150, -1.4500, 22500, 2017),
    ("ST17", "Oxford Cowley Road", "Oxford", "Metro", "DC02", 51.7450, -1.2200, 19500, 2016),
    ("ST18", "Northampton Abington Express", "Northampton", "Express", "DC02", 52.2400, -0.8800, 3300, 2019),
    ("ST19", "Stoke Hanley Express", "Stoke-on-Trent", "Express", "DC02", 53.0250, -2.1750, 3100, 2020),
    ("ST20", "Wolverhampton Express", "Wolverhampton", "Express", "DC02", 52.5860, -2.1290, 3000, 2022),
    ("ST21", "London Croydon Purley Way", "London", "Large", "DC03", 51.3600, -0.1150, 53000, 2005),
    ("ST22", "Reading Oxford Road", "Reading", "Large", "DC03", 51.4600, -0.9950, 46000, 2011),
    ("ST23", "Southampton Portswood", "Southampton", "Large", "DC03", 50.9250, -1.3900, 47000, 2010),
    ("ST24", "Bristol Cribbs", "Bristol", "Large", "DC03", 51.5250, -2.6000, 52000, 2009),
    ("ST25", "Brighton Hove", "Brighton", "Metro", "DC03", 50.8310, -0.1720, 20000, 2014),
    ("ST26", "Guildford Woodbridge", "Guildford", "Metro", "DC03", 51.2440, -0.5850, 19000, 2016),
    ("ST27", "Exeter Sowton", "Exeter", "Metro", "DC03", 50.7220, -3.4700, 21500, 2015),
    ("ST28", "London Kensington Express", "London", "Express", "DC03", 51.4990, -0.1930, 2800, 2021),
    ("ST29", "Bournemouth Square Express", "Bournemouth", "Express", "DC03", 50.7200, -1.8790, 3000, 2020),
    ("ST30", "Portsmouth Southsea Express", "Portsmouth", "Express", "DC03", 50.7860, -1.0880, 3200, 2022),
]

FORMAT_MULT = {"Large": 1.8, "Metro": 1.0, "Express": 0.45}
FORMAT_SAFETY = {"Large": 0.9, "Metro": 0.75, "Express": 0.45}  # store cover beyond next-day need
FORMAT_RANGE = {"Large": 1.00, "Metro": 0.86, "Express": 0.55}

# ---------------------------------------------------------------- Suppliers
# id, name, country, origin, route, lead_time, order_days (0=Mon), arrival_age, on_time, in_full,
# contracted OTIF %, payment terms text
SUPPLIERS = [
    ("SUP01", "Agro Levante S.L.", "Spain", "Murcia", "Road freight via France, Channel crossing", 4, (0, 2, 4), 3, 0.82, 0.86, 95),
    ("SUP02", "Huerta del Sur Cooperativa", "Spain", "Huelva", "Road freight via France, Channel crossing", 4, (0, 2, 4), 2, 0.95, 0.96, 93),
    ("SUP03", "Frutas Valencia S.A.", "Spain", "Valencia", "Road freight via France, Channel crossing", 5, (0, 3), 4, 0.95, 0.965, 93),
    ("SUP04", "Souss Valley Growers", "Morocco", "Agadir", "Road freight via Spain and France", 6, (0, 3), 3, 0.91, 0.93, 92),
    ("SUP05", "Westland Glasshouse B.V.", "Netherlands", "Westland", "Rotterdam - Harwich ferry", 2, (0, 1, 2, 3, 4, 5), 1, 0.97, 0.98, 95),
    ("SUP06", "Andes Fresh Imports Ltd", "Peru", "Ica (via UK import desk)", "Sea freight to Tilbury, UK import desk", 3, (0, 2, 4), 6, 0.955, 0.955, 93),
    ("SUP07", "Cape Citrus Exporters", "South Africa", "Western Cape", "Sea freight to London Gateway", 5, (1, 4), 9, 0.95, 0.96, 93),
    ("SUP08", "Kent Orchards Ltd", "United Kingdom", "Kent", "UK road", 2, (0, 1, 2, 3, 4, 5), 1, 0.98, 0.985, 96),
    ("SUP09", "Fenland Fresh Produce", "United Kingdom", "Lincolnshire", "UK road", 1, (0, 1, 2, 3, 4, 5, 6), 1, 0.975, 0.98, 95),
    ("SUP10", "Cornish Leaf Co", "United Kingdom", "Cornwall", "UK road", 1, (0, 1, 2, 3, 4, 5, 6), 1, 0.965, 0.975, 95),
    ("SUP11", "Rift Valley Fresh", "Kenya", "Naivasha", "Air freight to Heathrow", 3, (0, 2, 4), 2, 0.91, 0.93, 92),
    ("SUP12", "Caribe Banana Ripeners", "United Kingdom", "Ripening centre, Coventry (Colombian fruit)", "UK road", 2, (0, 1, 2, 3, 4, 5), 2, 0.98, 0.985, 96),
    ("SUP13", "Pennine Dairies Ltd", "United Kingdom", "Yorkshire", "UK road", 1, (0, 1, 2, 3, 4, 5, 6), 1, 0.985, 0.985, 96),
    ("SUP14", "Severn Vale Milk Co", "United Kingdom", "Gloucestershire", "UK road", 1, (0, 1, 2, 3, 4, 5, 6), 1, 0.975, 0.98, 95),
    ("SUP15", "Cotswold Creamery", "United Kingdom", "Oxfordshire", "UK road", 2, (0, 1, 2, 3, 4, 5), 1, 0.96, 0.965, 95),
    ("SUP16", "Attica Yoghurt S.A.", "Greece", "Attica", "Road and sea freight via Italy and France", 6, (0, 3), 5, 0.92, 0.94, 92),
    ("SUP17", "Normandie Laiterie", "France", "Normandy", "Caen - Portsmouth ferry", 4, (1, 4), 3, 0.93, 0.95, 93),
    ("SUP18", "Somerset Cheddar Co", "United Kingdom", "Somerset", "UK road", 2, (0, 2, 4), 7, 0.985, 0.99, 97),
    ("SUP19", "Highland Cheese Co", "United Kingdom", "Aberdeenshire", "UK road", 3, (0, 3), 5, 0.965, 0.975, 95),
    ("SUP20", "Munster Butter Co-op", "Ireland", "Munster", "Rosslare - Pembroke ferry", 3, (0, 2, 4), 5, 0.975, 0.98, 95),
    ("SUP21", "Nordic Oat Co AB", "Sweden", "Skane", "Road and sea via Rotterdam", 5, (1, 4), 6, 0.955, 0.97, 93),
]
IBERIAN_SUPPLIERS = ("SUP01", "SUP02", "SUP03", "SUP04")
HEATWAVE_CAPPED_SUPPLIERS = ("SUP13", "SUP14", "SUP15")  # domestic dairy, +10% max surge capacity

# ---------------------------------------------------------------- Subcategory behaviour
# seasonal amplitude, peak day-of-year, heat beta (per degC above 21), cold beta (per degC below 6),
# annual trend
SUBCATS = {
    "Salad & Leaves":        (0.30, 200, 0.060, 0.000, 0.02),
    "Tomatoes & Salad Veg":  (0.18, 200, 0.030, 0.000, 0.02),
    "Berries":               (0.40, 185, 0.050, 0.000, 0.05),
    "Citrus":                (0.20, 15, 0.000, 0.000, 0.01),
    "Stone Fruit & Grapes":  (0.15, 205, 0.030, 0.000, 0.02),
    "Apples & Pears":        (0.12, 300, 0.000, 0.000, 0.00),
    "Bananas":               (0.05, 30, 0.000, 0.000, 0.01),
    "Root Veg & Potatoes":   (0.18, 10, -0.020, 0.020, 0.01),
    "Herbs & Greens":        (0.15, 190, 0.020, 0.000, 0.03),
    "Milk":                  (0.04, 30, 0.030, 0.000, 0.00),
    "Yoghurt":               (0.10, 20, 0.050, 0.000, 0.03),
    "Cheese":                (0.10, 355, -0.005, 0.000, 0.02),
    "Butter & Spreads":      (0.10, 340, -0.010, 0.000, 0.01),
    "Cream":                 (0.15, 190, 0.040, 0.000, 0.01),
    "Plant-Based Drinks":    (0.10, 20, 0.020, 0.000, 0.18),
}

# Christmas multipliers for Dec 18-24 (by subcategory; default 1.25)
XMAS = {"Cream": 2.6, "Cheese": 1.8, "Root Veg & Potatoes": 1.8, "Butter & Spreads": 1.5,
        "Citrus": 1.5, "Stone Fruit & Grapes": 1.5, "Herbs & Greens": 1.4, "Salad & Leaves": 0.9,
        "Berries": 1.3}

# ---------------------------------------------------------------- Products
# name, subcategory, pack, supplier, shelf life days (total from pack), case pack,
# base daily units per Metro store, price GBP, pack_type tag ("" or "Big Pot")
P = "Fresh Produce"
D = "Chilled Dairy"
PRODUCTS = [
    # Salad & Leaves
    ("Iceberg Lettuce", "Salad & Leaves", "each", "SUP01", 11, 12, 14, 0.75, ""),
    ("Little Gem Lettuce", "Salad & Leaves", "2 pack", "SUP01", 11, 12, 9, 0.95, ""),
    ("Romaine Lettuce Hearts", "Salad & Leaves", "2 pack", "SUP01", 11, 12, 7, 1.10, ""),
    ("Mixed Salad Leaves", "Salad & Leaves", "120g", "SUP10", 7, 12, 11, 1.00, ""),
    ("Baby Spinach", "Salad & Leaves", "200g", "SUP10", 7, 12, 10, 1.45, ""),
    ("Wild Rocket", "Salad & Leaves", "60g", "SUP10", 7, 12, 7, 0.95, ""),
    ("Watercress", "Salad & Leaves", "85g", "SUP10", 7, 12, 3, 1.10, ""),
    ("Herb Salad", "Salad & Leaves", "100g", "SUP10", 7, 12, 4, 1.25, ""),
    ("Caesar Salad Kit", "Salad & Leaves", "250g", "SUP10", 7, 8, 5, 2.50, ""),
    ("Coleslaw Mix", "Salad & Leaves", "300g", "SUP10", 8, 12, 4, 0.90, ""),
    # Tomatoes & Salad Veg
    ("Cherry Tomatoes", "Tomatoes & Salad Veg", "250g", "SUP05", 14, 12, 16, 0.99, ""),
    ("Vine Tomatoes", "Tomatoes & Salad Veg", "6 pack", "SUP05", 14, 10, 9, 1.65, ""),
    ("Salad Tomatoes", "Tomatoes & Salad Veg", "6 pack", "SUP01", 13, 12, 8, 0.85, ""),
    ("Baby Plum Tomatoes", "Tomatoes & Salad Veg", "325g", "SUP04", 14, 12, 8, 1.40, ""),
    ("Cucumber", "Tomatoes & Salad Veg", "each", "SUP05", 12, 12, 15, 0.75, ""),
    ("Mixed Peppers", "Tomatoes & Salad Veg", "3 pack", "SUP01", 14, 12, 12, 1.60, ""),
    ("Red Pepper", "Tomatoes & Salad Veg", "each", "SUP05", 14, 12, 8, 0.70, ""),
    ("Spring Onions", "Tomatoes & Salad Veg", "bunch", "SUP09", 9, 12, 7, 0.60, ""),
    ("Celery", "Tomatoes & Salad Veg", "each", "SUP01", 14, 12, 5, 0.85, ""),
    ("Avocados Ripe & Ready", "Tomatoes & Salad Veg", "2 pack", "SUP06", 14, 10, 9, 1.90, ""),
    ("Radishes", "Tomatoes & Salad Veg", "240g", "SUP09", 10, 12, 3, 0.70, ""),
    # Berries
    ("Strawberries", "Berries", "400g", "SUP02", 9, 10, 12, 3.00, ""),
    ("Strawberries", "Berries", "227g", "SUP02", 9, 12, 9, 2.00, ""),
    ("Raspberries", "Berries", "150g", "SUP04", 9, 12, 8, 2.50, ""),
    ("Blueberries", "Berries", "150g", "SUP06", 21, 12, 11, 2.25, ""),
    ("Blueberries", "Berries", "300g", "SUP06", 21, 10, 6, 3.75, ""),
    ("Blackberries", "Berries", "150g", "SUP04", 9, 12, 4, 2.25, ""),
    ("Mixed Berries", "Berries", "300g", "SUP02", 9, 10, 3, 4.00, ""),
    # Citrus
    ("Easy Peeler Mandarins", "Citrus", "600g", "SUP07", 35, 10, 13, 1.85, ""),
    ("Oranges", "Citrus", "5 pack", "SUP03", 30, 10, 8, 1.75, ""),
    ("Lemons", "Citrus", "4 pack", "SUP03", 30, 12, 9, 1.10, ""),
    ("Limes", "Citrus", "4 pack", "SUP03", 25, 12, 5, 1.10, ""),
    ("Grapefruit", "Citrus", "each", "SUP07", 30, 12, 2, 0.65, ""),
    ("Large Oranges", "Citrus", "each", "SUP03", 30, 12, 5, 0.45, ""),
    # Stone Fruit & Grapes
    ("Nectarines", "Stone Fruit & Grapes", "4 pack", "SUP03", 12, 10, 5, 2.00, ""),
    ("Peaches", "Stone Fruit & Grapes", "4 pack", "SUP03", 12, 10, 4, 2.00, ""),
    ("Plums", "Stone Fruit & Grapes", "400g", "SUP03", 14, 10, 3, 1.75, ""),
    ("Red Seedless Grapes", "Stone Fruit & Grapes", "500g", "SUP07", 21, 10, 9, 2.20, ""),
    ("White Seedless Grapes", "Stone Fruit & Grapes", "500g", "SUP07", 21, 10, 7, 2.20, ""),
    ("Cherries", "Stone Fruit & Grapes", "300g", "SUP03", 12, 10, 3, 3.50, ""),
    # Apples & Pears
    ("Gala Apples", "Apples & Pears", "6 pack", "SUP08", 35, 10, 11, 1.65, ""),
    ("Braeburn Apples", "Apples & Pears", "6 pack", "SUP08", 35, 10, 6, 1.75, ""),
    ("Pink Lady Apples", "Apples & Pears", "4 pack", "SUP08", 35, 10, 8, 2.50, ""),
    ("Granny Smith Apples", "Apples & Pears", "6 pack", "SUP08", 35, 10, 4, 1.75, ""),
    ("Conference Pears", "Apples & Pears", "4 pack", "SUP08", 28, 10, 5, 1.60, ""),
    ("Bramley Cooking Apples", "Apples & Pears", "each", "SUP08", 35, 12, 2, 0.55, ""),
    # Bananas
    ("Bananas", "Bananas", "5 pack", "SUP12", 7, 10, 30, 0.95, ""),
    ("Fairtrade Bananas", "Bananas", "5 pack", "SUP12", 7, 10, 12, 1.15, ""),
    ("Baby Bananas", "Bananas", "8 pack", "SUP12", 7, 10, 3, 1.45, ""),
    ("Loose Bananas", "Bananas", "each", "SUP12", 7, 40, 25, 0.20, ""),
    # Root Veg & Potatoes
    ("Carrots", "Root Veg & Potatoes", "1kg", "SUP09", 21, 10, 14, 0.69, ""),
    ("Baby Potatoes", "Root Veg & Potatoes", "1kg", "SUP09", 21, 10, 9, 1.25, ""),
    ("Maris Piper Potatoes", "Root Veg & Potatoes", "2.5kg", "SUP09", 28, 6, 9, 1.95, ""),
    ("Sweet Potatoes", "Root Veg & Potatoes", "1kg", "SUP09", 28, 10, 6, 1.35, ""),
    ("Brown Onions", "Root Veg & Potatoes", "1kg", "SUP09", 35, 10, 10, 0.89, ""),
    ("Red Onions", "Root Veg & Potatoes", "3 pack", "SUP09", 35, 12, 6, 0.79, ""),
    ("Parsnips", "Root Veg & Potatoes", "500g", "SUP09", 21, 12, 4, 0.75, ""),
    ("Broccoli", "Root Veg & Potatoes", "each", "SUP09", 9, 12, 14, 0.69, ""),
    ("Cauliflower", "Root Veg & Potatoes", "each", "SUP09", 10, 10, 6, 1.10, ""),
    ("Brussels Sprouts", "Root Veg & Potatoes", "500g", "SUP09", 10, 12, 2, 1.05, ""),
    ("Garlic", "Root Veg & Potatoes", "4 pack", "SUP09", 40, 12, 5, 0.85, ""),
    ("Leeks", "Root Veg & Potatoes", "500g", "SUP09", 14, 12, 4, 1.15, ""),
    ("Closed Cup Mushrooms", "Root Veg & Potatoes", "300g", "SUP09", 8, 12, 12, 1.05, ""),
    # Herbs & Greens
    ("Basil", "Herbs & Greens", "30g", "SUP11", 9, 12, 4, 0.85, ""),
    ("Coriander", "Herbs & Greens", "30g", "SUP11", 9, 12, 4, 0.85, ""),
    ("Mint", "Herbs & Greens", "30g", "SUP11", 9, 12, 3, 0.85, ""),
    ("Flat Leaf Parsley", "Herbs & Greens", "30g", "SUP11", 9, 12, 3, 0.85, ""),
    ("Fine Green Beans", "Herbs & Greens", "200g", "SUP11", 10, 12, 8, 1.25, ""),
    ("Tenderstem Broccoli", "Herbs & Greens", "200g", "SUP11", 10, 12, 7, 2.00, ""),
    ("Sugar Snap Peas", "Herbs & Greens", "150g", "SUP11", 10, 12, 4, 1.40, ""),
    ("Mangetout", "Herbs & Greens", "150g", "SUP11", 10, 12, 3, 1.40, ""),
    # Milk
    ("Semi-Skimmed Milk", "Milk", "4 pints", "SUP13", 10, 6, 46, 1.65, ""),
    ("Semi-Skimmed Milk", "Milk", "2 pints", "SUP13", 10, 8, 30, 1.25, ""),
    ("Whole Milk", "Milk", "4 pints", "SUP13", 10, 6, 22, 1.65, ""),
    ("Whole Milk", "Milk", "2 pints", "SUP14", 10, 8, 16, 1.25, ""),
    ("Skimmed Milk", "Milk", "2 pints", "SUP14", 10, 8, 7, 1.25, ""),
    ("1% Fat Milk", "Milk", "4 pints", "SUP13", 10, 6, 8, 1.65, ""),
    ("Organic Semi-Skimmed Milk", "Milk", "2 pints", "SUP14", 10, 8, 5, 1.70, ""),
    ("Lactose Free Semi-Skimmed Milk", "Milk", "1 litre", "SUP14", 14, 8, 5, 1.60, ""),
    ("Filtered Whole Milk", "Milk", "2 litres", "SUP13", 21, 6, 8, 2.45, ""),
    # Yoghurt
    ("Greek Style Natural Yoghurt", "Yoghurt", "500g", "SUP16", 24, 6, 10, 1.65, "Big Pot"),
    ("Greek Yoghurt", "Yoghurt", "1kg", "SUP16", 24, 4, 6, 3.50, "Big Pot"),
    ("Natural Yoghurt", "Yoghurt", "500g", "SUP15", 21, 6, 7, 0.95, "Big Pot"),
    ("Skyr Natural", "Yoghurt", "450g", "SUP17", 24, 6, 5, 2.10, "Big Pot"),
    ("Luxury Strawberry Yoghurt", "Yoghurt", "450g", "SUP15", 21, 6, 4, 1.85, "Big Pot"),
    ("Strawberry Yoghurt", "Yoghurt", "4 x 125g", "SUP15", 21, 8, 8, 1.40, ""),
    ("Fat Free Vanilla Yoghurt", "Yoghurt", "4 x 120g", "SUP15", 21, 8, 6, 1.50, ""),
    ("Kids Fromage Frais", "Yoghurt", "6 x 45g", "SUP17", 21, 8, 6, 1.60, ""),
    ("Probiotic Yoghurt Drinks", "Yoghurt", "8 x 100g", "SUP15", 28, 8, 7, 2.75, ""),
    ("Coconut Yoghurt Alternative", "Yoghurt", "350g", "SUP21", 30, 6, 3, 2.00, ""),
    # Cheese
    ("Mature Cheddar", "Cheese", "400g", "SUP18", 70, 8, 13, 3.75, ""),
    ("Extra Mature Cheddar", "Cheese", "350g", "SUP18", 70, 8, 8, 3.95, ""),
    ("Mild Cheddar", "Cheese", "400g", "SUP18", 70, 8, 6, 3.50, ""),
    ("Red Leicester", "Cheese", "400g", "SUP18", 70, 8, 3, 3.50, ""),
    ("Cheddar Slices", "Cheese", "10 slices", "SUP18", 50, 10, 6, 2.25, ""),
    ("Grated Mozzarella", "Cheese", "250g", "SUP19", 35, 10, 8, 2.35, ""),
    ("Mozzarella Ball", "Cheese", "125g", "SUP19", 25, 12, 7, 0.95, ""),
    ("Cottage Cheese", "Cheese", "300g", "SUP19", 18, 8, 4, 1.35, ""),
    ("Soft Cheese", "Cheese", "180g", "SUP19", 30, 10, 6, 1.30, ""),
    ("Halloumi", "Cheese", "225g", "SUP16", 60, 10, 6, 2.75, ""),
    ("Feta", "Cheese", "200g", "SUP16", 60, 10, 4, 2.20, ""),
    ("Brie", "Cheese", "200g", "SUP17", 30, 8, 4, 2.10, ""),
    ("Italian Hard Cheese", "Cheese", "200g", "SUP17", 90, 8, 3, 2.90, ""),
    ("Blue Stilton", "Cheese", "200g", "SUP19", 45, 8, 2, 2.80, ""),
    # Butter & Spreads
    ("Salted Butter", "Butter & Spreads", "250g", "SUP20", 70, 10, 12, 2.15, ""),
    ("Unsalted Butter", "Butter & Spreads", "250g", "SUP20", 70, 10, 5, 2.15, ""),
    ("Spreadable Butter", "Butter & Spreads", "500g", "SUP20", 60, 8, 8, 3.60, ""),
    ("Buttery Spread", "Butter & Spreads", "500g", "SUP14", 60, 8, 6, 1.95, ""),
    ("Plant Butter Block", "Butter & Spreads", "250g", "SUP21", 60, 10, 2, 2.40, ""),
    # Cream
    ("Double Cream", "Cream", "300ml", "SUP15", 12, 12, 7, 1.55, ""),
    ("Single Cream", "Cream", "300ml", "SUP15", 12, 12, 4, 1.05, ""),
    ("Whipping Cream", "Cream", "300ml", "SUP15", 12, 12, 3, 1.25, ""),
    ("Clotted Cream", "Cream", "227g", "SUP15", 14, 8, 2, 2.35, ""),
    ("Soured Cream", "Cream", "300ml", "SUP15", 14, 12, 3, 0.95, ""),
    ("Creme Fraiche", "Cream", "300ml", "SUP17", 18, 12, 3, 1.15, ""),
    ("Aerosol Squirty Cream", "Cream", "250g", "SUP15", 30, 8, 2, 1.85, ""),
    # Plant-Based Drinks
    ("Oat Drink", "Plant-Based Drinks", "1 litre", "SUP21", 30, 8, 9, 1.80, ""),
    ("Barista Oat Drink", "Plant-Based Drinks", "1 litre", "SUP21", 30, 8, 4, 2.10, ""),
    ("Almond Drink", "Plant-Based Drinks", "1 litre", "SUP21", 30, 8, 4, 1.90, ""),
    ("Soya Drink", "Plant-Based Drinks", "1 litre", "SUP21", 30, 8, 4, 1.40, ""),
    ("Coconut Drink", "Plant-Based Drinks", "1 litre", "SUP21", 30, 8, 2, 1.70, ""),
]

DAIRY_SUBCATS = {"Milk", "Yoghurt", "Cheese", "Butter & Spreads", "Cream", "Plant-Based Drinks"}

# Product-level overrides for seasonality: name -> (amp, peak)
SEASON_OVERRIDE = {
    "Nectarines": (0.60, 205), "Peaches": (0.60, 205), "Plums": (0.45, 230), "Cherries": (0.70, 190),
    "Red Seedless Grapes": (0.12, 355), "White Seedless Grapes": (0.12, 355),
    "Brussels Sprouts": (0.60, 355), "Parsnips": (0.40, 355), "Easy Peeler Mandarins": (0.35, 355),
    "Strawberries": (0.45, 180), "Clotted Cream": (0.35, 185), "Halloumi": (0.25, 200),
}
XMAS_OVERRIDE = {"Brussels Sprouts": 6.0, "Parsnips": 3.5, "Double Cream": 3.2, "Blue Stilton": 4.0,
                 "Brie": 2.4, "Clotted Cream": 1.8, "Easy Peeler Mandarins": 1.9, "Aerosol Squirty Cream": 2.8}

# ---------------------------------------------------------------- Calendar
BANK_HOLIDAYS = {
    "2024-12-25": "Christmas Day", "2024-12-26": "Boxing Day", "2025-01-01": "New Year's Day",
    "2025-04-18": "Good Friday", "2025-04-21": "Easter Monday", "2025-05-05": "Early May Bank Holiday",
    "2025-05-26": "Spring Bank Holiday", "2025-08-25": "Summer Bank Holiday",
    "2025-12-25": "Christmas Day", "2025-12-26": "Boxing Day", "2026-01-01": "New Year's Day",
    "2026-04-03": "Good Friday", "2026-04-06": "Easter Monday", "2026-05-04": "Early May Bank Holiday",
    "2026-05-25": "Spring Bank Holiday", "2026-08-31": "Summer Bank Holiday",
}
EASTER_SUNDAYS = ("2025-04-20", "2026-04-05")

# ---------------------------------------------------------------- Disruption events
EVENTS = [
    dict(event_id="EV01", name="North DC WMS cyber incident", type="DC Outage",
         start="2025-11-17", end="2025-11-21", status="Closed", severity="Critical",
         dc="DC01", region="North", category="All", suppliers="",
         summary="Ransomware attack on the North DC warehouse management system. No receiving or dispatch for five days; "
                 "inbound supplier loads were turned away. Dispatch restarted at 50% capacity on 22 Nov and 80% on 23 Nov."),
    dict(event_id="EV02", name="Iberian freight disruption", type="Supplier / Transport Disruption",
         start="2026-03-09", end="2026-03-29", status="Closed", severity="High",
         dc="", region="All", category="Fresh Produce", suppliers="SUP01,SUP02,SUP03,SUP04",
         summary="Farmer protests blockading French motorways and ports combined with storm cancellations in the Bay of Biscay. "
                 "Loads from Spanish and Moroccan suppliers delayed 3-6 days, around 12% of loads cancelled and part-loads short-shipped."),
    dict(event_id="EV03", name="Big Pot Yoghurt Fortnight promotion", type="Promotion Planning Failure",
         start="2026-05-04", end="2026-05-17", status="Closed", severity="Medium",
         dc="", region="All", category="Chilled Dairy", suppliers="SUP15,SUP16,SUP17",
         summary="National 2 for 4 GBP promotion on large yoghurt pots. The promotional uplift was not loaded into the forecast, "
                 "so DC and store orders stayed at baseline while demand more than doubled."),
    dict(event_id="EV04", name="July 2026 heatwave", type="Weather / Demand Surge",
         start="2026-07-13", end="2026-07-22", status="Closed", severity="High",
         dc="", region="All", category="All", suppliers="SUP13,SUP14,SUP15",
         summary="Ten-day heatwave with maximum temperatures above 32C in the South. Demand for milk, yoghurt, cream, salads "
                 "and berries surged; domestic dairy suppliers could only flex volumes by around 10%."),
    dict(event_id="EV05", name="Souss Valley packhouse labour shortage", type="Supplier Disruption",
         start="2026-09-18", end="", status="Ongoing", severity="Medium",
         dc="", region="All", category="Fresh Produce", suppliers="SUP04",
         summary="Labour shortage at Souss Valley Growers' Agadir packhouse. Loads running 2-4 days late with heavy short-shipping "
                 "on raspberries, blackberries and baby plum tomatoes. Still open at the end of September 2026."),
    dict(event_id="EV06", name="Midlands DC planned WMS upgrade", type="Planned DC Downtime",
         start="2026-10-12", end="2026-10-14", status="Planned", severity="High",
         dc="DC02", region="Midlands", category="All", suppliers="",
         summary="Planned three-day cut-over to a new warehouse management system at the Midlands DC. "
                 "Contingency plan under review; use the what-if scenario to size the risk."),
]

LEAN_POLICY_NOTE = "South DC Inventory Reduction Programme"
