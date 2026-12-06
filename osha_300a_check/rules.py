import json

FIRST_COLUMNS = ['id', 'establishment_name', 'establishment_id', 'ein', 'company_name', 'street_address', 'city', 'state', 'zip_code', 'naics_code', 'naics_year', 'industry_description', 'establishment_type', 'size', 'annual_average_employees', 'total_hours_worked', 'no_injuries_illnesses', 'total_deaths', 'total_dafw_cases', 'total_djtr_cases', 'total_other_cases', 'total_dafw_days', 'total_djtr_days', 'total_injuries', 'total_skin_disorders', 'total_respiratory_conditions', 'total_poisonings', 'total_hearing_loss', 'total_other_illnesses']
ORDERS = {'created-first': FIRST_COLUMNS + ['created_timestamp', 'change_reason', 'year_filing_for'], 'reason-first': FIRST_COLUMNS + ['change_reason', 'created_timestamp', 'year_filing_for']}
ALL_COLUMNS = ORDERS['created-first']
ID_COLUMNS = ['id', 'establishment_id', 'naics_code', 'year_filing_for']
OPTIONAL_ID_COLUMNS = ['naics_year']
CODE_COLUMNS = {'size': ['1', '2', '21', '22', '3'], 'no_injuries_illnesses': ['1', '2']}
OPTIONAL_CODE_COLUMNS = {'establishment_type': ['1', '2', '3']}
CASE_COLUMNS = ['total_deaths', 'total_dafw_cases', 'total_djtr_cases', 'total_other_cases']
KIND_COLUMNS = ['total_injuries', 'total_skin_disorders', 'total_respiratory_conditions', 'total_poisonings', 'total_hearing_loss', 'total_other_illnesses']
MEASURE_COLUMNS = ['annual_average_employees', 'total_hours_worked'] + CASE_COLUMNS + ['total_dafw_days', 'total_djtr_days'] + KIND_COLUMNS
SIZE_MAX = {'1': (19, 'fewer than 20 people'), '2': (249, '20 to 249 people'), '21': (99, '20 to 99 people'), '22': (249, '100 to 249 people')}
HOURS_PER_YEAR = 8760
DAYS_CAP = 180
LEADING_ZERO_STATES = ('CT', 'MA', 'ME', 'NH', 'NJ', 'PR', 'RI', 'VT', 'VI')
WHOLE = r'-?[0-9]{1,15}'
ID = r'[0-9]{1,15}'
STATE = r'[A-Z]{2}'
DATE = r'(?:1[0-2]|0?[1-9])/(?:3[01]|[12][0-9]|0?[1-9])/[0-9]{4}'
DATE_ONLY = DATE
DATE_TIME = DATE + r' (?:[01]?[0-9]|2[0-3]):[0-5][0-9](?::[0-5][0-9])?'
ZIP_OK = r'[0-9]{5}(?:-?[0-9]{4})?'
ZIP_SCI = r'[0-9]{1,5}(?:\.[0-9]{1,8})?[Ee]\+?[0-9]{1,2}'
ZIP_SHORT = r'[0-9]{1,4}'
EIN_OK = r'[0-9]{9}'
EIN_SHORT = r'[0-9]{1,8}'
NAICS_PREFIX = r'[0-9]{2,6}'

def show(text: str) -> str:
    return json.dumps(text[:40])
