import random
import re
import sqlite3
from datetime import date, timedelta

from faker import Faker

## Settings
NUM_EMPLOYEES = 100_000
EMAIL_DOMAIN = "company.com"
REFERENCE_DATE = date(2026, 12, 21)   # "today" for the dataset, fixed so every run is identical
SEED = 42

random.seed(SEED)
Faker.seed(SEED)
fake = Faker("en_IN")   # Indian names

## Lookup data
# domain -> salary multiplier (how well the domain pays relative to average), hiring weight
DOMAINS = {
    "Data Science":       (1.25, 7),
    "Machine Learning":   (1.35, 4),
    "Data Engineering":   (1.20, 5),
    "Cloud":              (1.20, 6),
    "DevOps":             (1.15, 6),
    "Cybersecurity":      (1.20, 4),
    "Backend":            (1.10, 12),
    "Frontend":           (1.00, 9),
    "Full Stack":         (1.10, 9),
    "Mobile":             (1.05, 5),
    "QA":                 (0.85, 8),
    "UI/UX Design":       (0.95, 3),
    "Product Management": (1.30, 3),
    "IT Support":         (0.65, 5),
    "Customer Support":   (0.60, 5),
    "HR":                 (0.75, 3),
    "Finance":            (0.85, 3),
    "Sales":              (0.80, 4),
    "Marketing":          (0.80, 3),
}
DOMAIN_NAMES = list(DOMAINS)
DOMAIN_WEIGHTS = [w for _, w in DOMAINS.values()]

# designation -> (min years of experience, base annual salary in INR)
DESIGNATIONS = [
    ("Intern",           0,  250_000),
    ("Associate",        0,  450_000),
    ("Senior Associate", 3,  800_000),
    ("Lead",             7, 1_400_000),
    ("Manager",         11, 2_200_000),
    ("Senior Manager",  16, 3_200_000),
    ("Director",        22, 5_000_000),
]

# designation -> notice period choices (days) and their weights
NOTICE_PERIODS = {
    "Intern":           ([0, 15],          [60, 40]),
    "Associate":        ([15, 30, 60],     [20, 55, 25]),
    "Senior Associate": ([30, 60, 90],     [35, 45, 20]),
    "Lead":             ([30, 60, 90],     [15, 45, 40]),
    "Manager":          ([60, 90],         [45, 55]),
    "Senior Manager":   ([60, 90],         [30, 70]),
    "Director":         ([90, 120],        [70, 30]),
}

# city -> salary multiplier (cost of living), hiring weight
CITIES = {
    "Bangalore":  (1.10, 22),
    "Hyderabad":  (1.05, 15),
    "Chennai":    (1.00, 14),
    "Pune":       (1.00, 12),
    "Mumbai":     (1.10, 10),
    "Gurugram":   (1.05, 8),
    "Noida":      (1.00, 7),
    "Kolkata":    (0.90, 5),
    "Ahmedabad":  (0.90, 3),
    "Kochi":      (0.90, 2),
    "Coimbatore": (0.85, 2),
}
CITY_NAMES = list(CITIES)
CITY_WEIGHTS = [w for _, w in CITIES.values()]


## Helper functions
def pick_designation(age, experience):
    """Highest level the person qualifies for, often 1-2 levels lower (not everyone gets promoted on time)."""
    if experience == 0 and age <= 23 and random.random() < 0.5:
        return "Intern"
    eligible = [d for d in DESIGNATIONS[1:] if experience >= d[1]]
    idx = len(eligible) - 1
    idx = max(0, idx - random.choices([0, 1, 2], weights=[45, 35, 20])[0])
    return eligible[idx][0]


def calculate_salary(designation, domain, city, experience):
    min_exp, base = next((d[1], d[2]) for d in DESIGNATIONS if d[0] == designation)
    years_in_level = max(0, experience - min_exp)
    salary = (
        base
        * DOMAINS[domain][0]
        * CITIES[city][0]
        * (1 + 0.04 * min(years_in_level, 10))   # small raise for each year spent in the level
        * random.lognormvariate(0, 0.15)         # natural variation between individuals
    )
    return int(round(salary, -3))   # round to nearest 1,000


def make_email(first, last, used_emails):
    clean = lambda s: re.sub(r"[^a-z]", "", s.lower())
    base = f"{clean(first)}.{clean(last)}"
    count = used_emails.get(base, 0) + 1
    used_emails[base] = count
    return f"{base}@{EMAIL_DOMAIN}" if count == 1 else f"{base}{count}@{EMAIL_DOMAIN}"


def generate_employee(emp_id, used_emails):
    gender = random.choices(["Male", "Female"], weights=[60, 40])[0]
    first = fake.first_name_male() if gender == "Male" else fake.first_name_female()
    last = fake.last_name()

    age = min(60, 21 + int(random.gammavariate(2, 4.5)))   # skewed young: most people 23-32, few above 45
    max_exp = age - 21                         # assume career starts around 21-22
    experience = round(max_exp * random.uniform(0.6, 1.0)) if max_exp > 0 else 0

    domain = random.choices(DOMAIN_NAMES, weights=DOMAIN_WEIGHTS)[0]
    city = random.choices(CITY_NAMES, weights=CITY_WEIGHTS)[0]
    designation = pick_designation(age, experience)
    salary = calculate_salary(designation, domain, city, experience)

    choices, weights = NOTICE_PERIODS[designation]
    notice_period = random.choices(choices, weights=weights)[0]

    # time at this company can't be more than total experience (interns joined within the last year)
    max_tenure_days = max(1, min(experience, 15)) * 365
    joining_date = REFERENCE_DATE - timedelta(days=random.randint(30, max_tenure_days))

    rating = random.choices([1, 2, 3, 4, 5], weights=[3, 10, 40, 35, 12])[0]

    return (
        emp_id,
        f"{first} {last}",
        age,
        gender,
        domain,
        designation,
        experience,
        salary,
        notice_period,
        city,
        joining_date.isoformat(),
        make_email(first, last, used_emails),
        rating,
    )


## Connect to sqlite
connection = sqlite3.connect("employee.db")
cursor = connection.cursor()

## Create the table (drop it first so the script can be re-run safely)
cursor.execute("DROP TABLE IF EXISTS EMPLOYEES")

table_info = """
create table EMPLOYEES(
    EMP_ID INT PRIMARY KEY,
    NAME VARCHAR(50),
    AGE INT,
    GENDER VARCHAR(10),
    DOMAIN VARCHAR(30),
    DESIGNATION VARCHAR(30),
    EXPERIENCE_YEARS INT,
    SALARY INT,
    NOTICE_PERIOD_DAYS INT,
    CITY VARCHAR(30),
    JOINING_DATE DATE,
    EMAIL VARCHAR(100),
    PERFORMANCE_RATING INT
)
"""
cursor.execute(table_info)

## Insert the records
print(f"Generating {NUM_EMPLOYEES:,} employees...")
used_emails = {}
records = [generate_employee(100001 + i, used_emails) for i in range(NUM_EMPLOYEES)]

cursor.executemany(
    "Insert Into EMPLOYEES values(?,?,?,?,?,?,?,?,?,?,?,?,?)",
    records,
)
connection.commit()

## Display some of the records
print("Sample of the inserted records")
data = cursor.execute("Select * from EMPLOYEES LIMIT 10")
for row in data:
    print(row)

total = cursor.execute("Select COUNT(*) from EMPLOYEES").fetchone()[0]
print(f"\nTotal employees inserted: {total:,}")

## Close the connection
connection.close()
