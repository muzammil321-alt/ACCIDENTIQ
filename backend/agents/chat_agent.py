"""Chat Agent (v13 speed, v12 city-matching): built-in assistant that explains the project AND does work.

Honest design (stated in the GUI, README and report):
  * This is NOT an LLM and uses NO API key. It is a built-in intent engine:
    it recognises a documented set of commands in English and Roman Urdu
    (short city forms too: LA, NYC, MIA, SF, airport codes like LAX/ORD),
    answers from the project's REAL files (metrics.json, hotspots.json),
    and performs actions by calling the project's own agents/services
    (Prediction Agent, Live Route Agent: Nominatim geocoding, OSRM real
    road routes, Open-Meteo live weather).
  * ALL replies are in English (v8), even when the command is typed in
    Roman Urdu.
  * Every number in a reply is read from those real sources at answer time.
    An unknown question gets an honest fallback listing what it CAN do -
    it never invents a number or pretends to understand what it does not.
  * Actions return a UI payload ({type: route|predict|hotspot|compare})
    that the frontend executes with the SAME rendering code as the manual
    buttons, so chat-driven results look and behave identically.

Supported intents (see README for example commands):
  detail: project overview, agents, model/results, why balanced model,
          why F1 not accuracy, how safest path is decided, limitations,
          dataset stats, pages/features guide, viva help
  action: route ("LA to SF safest path", "route MIA to ORL",
          "Miami Orlando route", "Miami se Orlando safest path"),
          predict ("predict at night in rain", "raat ko barish mein
          predict karo"), hotspot (most dangerous city/state, a city's
          detail / peak hour), live weather ("weather in Miami",
          "houst ka mausam"), compare ("compare day and night rain")
  small talk: help, greeting, thanks; small context for follow-ups
          ("and Orlando to Tampa?", "now at night").
"""
import difflib, json, os, re
from datetime import datetime
from .live_agent import LiveServiceError
from .common import log_line
RISK = {1: 'Low', 2: 'Medium', 3: 'High', 4: 'Critical'}
SEV_PLAIN = {1: 'Very Small', 2: 'Medium', 3: 'Serious', 4: 'Very Dangerous'}
SEV_MEANING = {1: 'A very small accident. Traffic is almost not affected.', 2: 'A medium accident. Traffic slows down for some time.', 3: 'A serious accident. Long traffic jam and possible injuries.', 4: 'A very dangerous accident. The road can stay blocked for a long time and serious injuries are possible.'}
STATE_NAMES = {'alabama': 'AL', 'alaska': 'AK', 'hawaii': 'HI',
               'maine': 'ME', 'new hampshire': 'NH', 'arizona': 'AZ', 'arkansas': 'AR', 'california': 'CA', 'colorado': 'CO', 'connecticut': 'CT', 'delaware': 'DE', 'florida': 'FL', 'georgia': 'GA', 'idaho': 'ID', 'illinois': 'IL', 'indiana': 'IN', 'iowa': 'IA', 'kansas': 'KS', 'kentucky': 'KY', 'louisiana': 'LA', 'maryland': 'MD', 'massachusetts': 'MA', 'michigan': 'MI', 'minnesota': 'MN', 'mississippi': 'MS', 'missouri': 'MO', 'montana': 'MT', 'nebraska': 'NE', 'nevada': 'NV', 'new jersey': 'NJ', 'new york': 'NY', 'north carolina': 'NC', 'north dakota': 'ND', 'ohio': 'OH', 'oklahoma': 'OK', 'oregon': 'OR', 'pennsylvania': 'PA', 'rhode island': 'RI', 'south carolina': 'SC', 'south dakota': 'SD', 'tennessee': 'TN', 'texas': 'TX', 'utah': 'UT', 'vermont': 'VT', 'virginia': 'VA', 'washington': 'WA', 'west virginia': 'WV', 'wisconsin': 'WI', 'wyoming': 'WY'}
STATE_CODES = set(STATE_NAMES.values()) | {'DC'}

# Short forms / nicknames / airport codes -> (canonical city, state).
# The user asked the agent to understand short city names ("LA", "MIA"...).
# Cities present in hotspots.json resolve to their real record; the rest
# (e.g. Boston, Las Vegas) resolve through live geocoding of "City, ST".
CITY_ALIASES = {
    'la': ('Los Angeles', 'CA'), 'l.a.': ('Los Angeles', 'CA'),
    'lax': ('Los Angeles', 'CA'),
    'nyc': ('New York', 'NY'), 'ny': ('New York', 'NY'),
    'jfk': ('New York', 'NY'), 'lga': ('New York', 'NY'),
    'new york city': ('New York', 'NY'),
    'sf': ('San Francisco', 'CA'), 'sfo': ('San Francisco', 'CA'),
    'dc': ('Washington', 'DC'), 'dca': ('Washington', 'DC'),
    'iad': ('Washington', 'DC'), 'washington dc': ('Washington', 'DC'),
    'mia': ('Miami', 'FL'),
    'orl': ('Orlando', 'FL'), 'mco': ('Orlando', 'FL'),
    'hou': ('Houston', 'TX'), 'iah': ('Houston', 'TX'),
    'chi': ('Chicago', 'IL'), 'ord': ('Chicago', 'IL'),
    'mdw': ('Chicago', 'IL'),
    'atl': ('Atlanta', 'GA'),
    'dal': ('Dallas', 'TX'), 'dfw': ('Dallas', 'TX'),
    'phx': ('Phoenix', 'AZ'),
    'sea': ('Seattle', 'WA'),
    'bos': ('Boston', 'MA'),
    'den': ('Denver', 'CO'),
    'lv': ('Las Vegas', 'NV'), 'las': ('Las Vegas', 'NV'),
    'vegas': ('Las Vegas', 'NV'),
    'sd': ('San Diego', 'CA'),
    'satx': ('San Antonio', 'TX'),
    'kc': ('Kansas City', 'MO'), 'mci': ('Kansas City', 'MO'),
    'stl': ('St. Louis', 'MO'), 'st louis': ('St. Louis', 'MO'),
    'nola': ('New Orleans', 'LA'), 'msy': ('New Orleans', 'LA'),
    'philly': ('Philadelphia', 'PA'), 'phl': ('Philadelphia', 'PA'),
    'aus': ('Austin', 'TX'), 'clt': ('Charlotte', 'NC'),
    'dtw': ('Detroit', 'MI'), 'msp': ('Minneapolis', 'MN'),
    'bna': ('Nashville', 'TN'), 'pdx': ('Portland', 'OR'),
    'okc': ('Oklahoma City', 'OK'), 'slc': ('Salt Lake City', 'UT'),
    'jax': ('Jacksonville', 'FL'), 'tpa': ('Tampa', 'FL'),
    'fll': ('Fort Lauderdale', 'FL'), 'ft lauderdale': ('Fort Lauderdale', 'FL'),
    'rsw': ('Fort Myers', 'FL'), 'ft myers': ('Fort Myers', 'FL'),
    'ft worth': ('Fort Worth', 'TX'),
    'sac': ('Sacramento', 'CA'), 'smf': ('Sacramento', 'CA'),
    'sjc': ('San Jose', 'CA'),
    'ind': ('Indianapolis', 'IN'), 'cmh': ('Columbus', 'OH'),
    'rdu': ('Raleigh', 'NC'), 'ric': ('Richmond', 'VA'),
    'btr': ('Baton Rouge', 'LA'), 'gsp': ('Greenville', 'SC'),
    'cae': ('Columbia', 'SC'), 'tus': ('Tucson', 'AZ'),
    'tul': ('Tulsa', 'OK'), 'oma': ('Omaha', 'NE'),
    'roc': ('Rochester', 'NY'), 'grr': ('Grand Rapids', 'MI'),
    'ont': ('Ontario', 'CA'),
    'sna': ('Anaheim', 'CA'), 'lgb': ('Long Beach', 'CA'),
    'bfl': ('Bakersfield', 'CA'),
    'fnt': ('Flint', 'MI'), 'ral': ('Riverside', 'CA'),
    'st paul': ('Saint Paul', 'MN'), 'st. paul': ('Saint Paul', 'MN'),
    'salt lake': ('Salt Lake City', 'UT'),
    # v12: full names of common cities outside the 60 hotspot cities, so
    # they geocode with the right state instead of fuzzy-matching a
    # different hotspot city (Santa Fe must never become San Diego).
    'boston': ('Boston', 'MA'), 'las vegas': ('Las Vegas', 'NV'),
    'saint louis': ('St. Louis', 'MO'), 'cincinnati': ('Cincinnati', 'OH'),
    'cleveland': ('Cleveland', 'OH'), 'pittsburgh': ('Pittsburgh', 'PA'),
    'baltimore': ('Baltimore', 'MD'), 'memphis': ('Memphis', 'TN'),
    'buffalo': ('Buffalo', 'NY'), 'santa fe': ('Santa Fe', 'NM'),
    'santa clara': ('Santa Clara', 'CA'),
    'fort collins': ('Fort Collins', 'CO'),
    'fort wayne': ('Fort Wayne', 'IN'), 'new haven': ('New Haven', 'CT'),
    'grand junction': ('Grand Junction', 'CO'),
    'el paso': ('El Paso', 'TX'),
    'colorado springs': ('Colorado Springs', 'CO'),
    'virginia beach': ('Virginia Beach', 'VA'), 'mesa': ('Mesa', 'AZ'),
    'albuquerque': ('Albuquerque', 'NM'), 'milwaukee': ('Milwaukee', 'WI'),
    'louisville': ('Louisville', 'KY'), 'hartford': ('Hartford', 'CT'),
    'providence': ('Providence', 'RI'), 'anchorage': ('Anchorage', 'AK'),
    'honolulu': ('Honolulu', 'HI'), 'boise': ('Boise', 'ID'),
    'reno': ('Reno', 'NV'), 'spokane': ('Spokane', 'WA'),
    'tacoma': ('Tacoma', 'WA'), 'eugene': ('Eugene', 'OR'),
    'salem': ('Salem', 'OR'), 'birmingham': ('Birmingham', 'AL'),
    'lexington': ('Lexington', 'KY'), 'greensboro': ('Greensboro', 'NC'),
    'durham': ('Durham', 'NC'), 'lincoln': ('Lincoln', 'NE'),
    'wichita': ('Wichita', 'KS'), 'arlington': ('Arlington', 'TX'),
    'plano': ('Plano', 'TX'), 'irving': ('Irving', 'TX'),
    'garland': ('Garland', 'TX'), 'laredo': ('Laredo', 'TX'),
    'lubbock': ('Lubbock', 'TX'), 'amarillo': ('Amarillo', 'TX'),
    'modesto': ('Modesto', 'CA'), 'oxnard': ('Oxnard', 'CA'),
    'fontana': ('Fontana', 'CA'), 'glendale': ('Glendale', 'AZ'),
    'chandler': ('Chandler', 'AZ'), 'scottsdale': ('Scottsdale', 'AZ'),
    'gilbert': ('Gilbert', 'AZ'), 'henderson': ('Henderson', 'NV'),
    'stockton': ('Stockton', 'CA'),
    # v12: home-region cities resolve with their country, so "Lahore"
    # can never become Lahore, Virginia. The reply names the country,
    # so the interpretation is never silent.
    'lahore': ('Lahore', 'Pakistan'), 'karachi': ('Karachi', 'Pakistan'),
    'islamabad': ('Islamabad', 'Pakistan'),
    'rawalpindi': ('Rawalpindi', 'Pakistan'),
    'faisalabad': ('Faisalabad', 'Pakistan'),
    'multan': ('Multan', 'Pakistan'), 'peshawar': ('Peshawar', 'Pakistan'),
    'quetta': ('Quetta', 'Pakistan'),
    'hyderabad': ('Hyderabad', 'Pakistan'),
    'sialkot': ('Sialkot', 'Pakistan'),
    'gujranwala': ('Gujranwala', 'Pakistan'),
    'bahawalpur': ('Bahawalpur', 'Pakistan'),
    'sargodha': ('Sargodha', 'Pakistan'),
    'abbottabad': ('Abbottabad', 'Pakistan'),
    'murree': ('Murree', 'Pakistan'), 'dubai': ('Dubai', 'UAE'),
    'abu dhabi': ('Abu Dhabi', 'UAE'), 'riyadh': ('Riyadh', 'Saudi Arabia'),
    'jeddah': ('Jeddah', 'Saudi Arabia'), 'doha': ('Doha', 'Qatar'),
    'kathmandu': ('Kathmandu', 'Nepal'), 'dhaka': ('Dhaka', 'Bangladesh'),
    'colombo': ('Colombo', 'Sri Lanka'), 'mumbai': ('Mumbai', 'India'),
}

# v13 SPEED: built-in city-centre coordinates for every known non-hotspot
# city above. Weather/route for a KNOWN city no longer waits on a
# Nominatim geocode call (that was 1-3 s of chat latency); unknown
# places still geocode exactly as asked, with the v12 verification.
CITY_COORDS = {
    ('Boston', 'MA'): (42.3601, -71.0589), ('Las Vegas', 'NV'): (36.1699, -115.1398),
    ('St. Louis', 'MO'): (38.6270, -90.1994), ('Cincinnati', 'OH'): (39.1031, -84.5120),
    ('Cleveland', 'OH'): (41.4993, -81.6944), ('Pittsburgh', 'PA'): (40.4406, -79.9959),
    ('Baltimore', 'MD'): (39.2904, -76.6122), ('Memphis', 'TN'): (35.1495, -90.0490),
    ('Buffalo', 'NY'): (42.8864, -78.8784), ('Santa Fe', 'NM'): (35.6870, -105.9378),
    ('Santa Clara', 'CA'): (37.3541, -121.9552), ('Fort Collins', 'CO'): (40.5853, -105.0844),
    ('Fort Wayne', 'IN'): (41.0793, -85.1394), ('New Haven', 'CT'): (41.3083, -72.9279),
    ('Grand Junction', 'CO'): (39.0639, -108.5506), ('El Paso', 'TX'): (31.7619, -106.4850),
    ('Colorado Springs', 'CO'): (38.8339, -104.8214), ('Virginia Beach', 'VA'): (36.8529, -75.9780),
    ('Mesa', 'AZ'): (33.4152, -111.8315), ('Albuquerque', 'NM'): (35.0844, -106.6504),
    ('Milwaukee', 'WI'): (43.0389, -87.9065), ('Louisville', 'KY'): (38.2527, -85.7585),
    ('Hartford', 'CT'): (41.7658, -72.6734), ('Providence', 'RI'): (41.8240, -71.4128),
    ('Anchorage', 'AK'): (61.2181, -149.9003), ('Honolulu', 'HI'): (21.3099, -157.8581),
    ('Boise', 'ID'): (43.6150, -116.2023), ('Reno', 'NV'): (39.5296, -119.8138),
    ('Spokane', 'WA'): (47.6588, -117.4260), ('Tacoma', 'WA'): (47.2529, -122.4443),
    ('Eugene', 'OR'): (44.0521, -123.0868), ('Salem', 'OR'): (44.9429, -123.0351),
    ('Birmingham', 'AL'): (33.5207, -86.8025), ('Lexington', 'KY'): (38.0406, -84.5037),
    ('Greensboro', 'NC'): (36.0726, -79.7920), ('Durham', 'NC'): (35.9940, -78.8986),
    ('Lincoln', 'NE'): (40.8136, -96.7026), ('Wichita', 'KS'): (37.6872, -97.3301),
    ('Arlington', 'TX'): (32.7357, -97.1081), ('Plano', 'TX'): (33.0198, -96.6989),
    ('Irving', 'TX'): (32.8140, -96.9489), ('Garland', 'TX'): (32.9126, -96.6389),
    ('Laredo', 'TX'): (27.5064, -99.5075), ('Lubbock', 'TX'): (33.5779, -101.8552),
    ('Amarillo', 'TX'): (35.1982, -101.8313), ('Modesto', 'CA'): (37.6391, -120.9969),
    ('Oxnard', 'CA'): (34.1975, -119.1771), ('Fontana', 'CA'): (34.0922, -117.4350),
    ('Glendale', 'AZ'): (33.5387, -112.1860), ('Chandler', 'AZ'): (33.3062, -111.8413),
    ('Scottsdale', 'AZ'): (33.4942, -111.9261), ('Gilbert', 'AZ'): (33.3528, -111.7890),
    ('Henderson', 'NV'): (36.0395, -114.9817), ('Stockton', 'CA'): (37.9577, -121.2908),
    ('Lahore', 'Pakistan'): (31.5204, 74.3587), ('Karachi', 'Pakistan'): (24.8608, 67.0011),
    ('Islamabad', 'Pakistan'): (33.7294, 73.0931), ('Rawalpindi', 'Pakistan'): (33.5651, 73.0169),
    ('Faisalabad', 'Pakistan'): (31.4504, 73.1350), ('Multan', 'Pakistan'): (30.1575, 71.5249),
    ('Peshawar', 'Pakistan'): (34.0151, 71.5249), ('Quetta', 'Pakistan'): (30.1798, 66.9750),
    ('Hyderabad', 'Pakistan'): (25.3960, 68.3578), ('Sialkot', 'Pakistan'): (32.4945, 74.5229),
    ('Gujranwala', 'Pakistan'): (32.1877, 74.1945), ('Bahawalpur', 'Pakistan'): (29.3956, 71.6836),
    ('Sargodha', 'Pakistan'): (32.0836, 72.6711), ('Abbottabad', 'Pakistan'): (34.1688, 73.2215),
    ('Murree', 'Pakistan'): (33.9070, 73.3943), ('Dubai', 'UAE'): (25.2048, 55.2708),
    ('Abu Dhabi', 'UAE'): (24.4539, 54.3773), ('Riyadh', 'Saudi Arabia'): (24.7136, 46.6753),
    ('Jeddah', 'Saudi Arabia'): (21.4858, 39.1925), ('Doha', 'Qatar'): (25.2854, 51.5310),
    ('Kathmandu', 'Nepal'): (27.7172, 85.3240), ('Dhaka', 'Bangladesh'): (23.8103, 90.4125),
    ('Colombo', 'Sri Lanka'): (6.9271, 79.8612), ('Mumbai', 'India'): (19.0760, 72.8777),
}

# words that must never fuzzy-match a city
_NO_FUZZY = {'route', 'safest', 'safe', 'path', 'best', 'weather', 'mausam',
             'predict', 'detail', 'details', 'model', 'result', 'results',
             'project', 'agents', 'agent', 'help', 'night', 'rain', 'city',
             'state', 'most', 'dangerous', 'compare', 'severity', 'traffic',
             'accident', 'accidents', 'live', 'road', 'roads', 'drive',
             'travel', 'from', 'please', 'show', 'find', 'give', 'tell',
             'what', 'which', 'where', 'when', 'hour', 'peak', 'rush',
             'today', 'tomorrow', 'tonight', 'winter', 'summer', 'spring',
             'autumn', 'fall', 'right', 'now', 'current', 'currently',
             'kaisa', 'kaisi', 'hai', 'mein', 'aaj', 'kitni', 'kitna',
             'seat', 'beach', 'downtown', 'north', 'south', 'east', 'west',
             'central', 'upper', 'lower', 'county', 'island', 'springs',
             'collins', 'wayne', 'haven', 'delhi', 'temperature', 'garmi',
             'sardi', 'morning', 'evening', 'afternoon', 'monday', 'tuesday',
             'wednesday', 'thursday', 'friday', 'saturday', 'sunday',
             'january', 'february', 'march', 'april', 'june', 'july',
             'august', 'september', 'october', 'november', 'december'}


def fmt_hour(h):
    if h is None:
        return '-'
    ap = 'AM' if h < 12 else 'PM'
    return f'{h % 12 or 12} {ap}'

def fmt_duration(minutes):
    minutes = int(minutes)
    if minutes < 60:
        return f'{minutes} min'
    h, m = divmod(minutes, 60)
    return f'{h} h {m} min' if m else f'{h} h'

class ChatAgent:
    name = 'Chat Agent'

    def __init__(self, models_dir, predictor, live, agents, logs=None):
        self.models_dir = models_dir
        self.predictor = predictor
        self.live = live
        self.agent_defs = agents
        self.logs = logs if logs is not None else []
        self.metrics = self._read('metrics.json') or {}
        self.hotspots = self._read('hotspots.json') or {}
        self.cities = self.hotspots.get('cities', [])
        self.ctx = {'last_route': None, 'last_predict': None, 'last_city': None}

    def _read(self, name):
        p = os.path.join(self.models_dir, name)
        return json.load(open(p)) if os.path.exists(p) else None

    def _hotspot_by_name(self, city_name):
        for c in self.cities:
            if c['city'].lower() == city_name.lower():
                return c
        return None

    # Generic first words of multi-word city names. A lone "fort", "san",
    # "new", "saint"... must NEVER fuzzy-claim a hotspot city: "Fort
    # Collins" is not Fort Lauderdale and "Santa Fe" is not San Diego (v12).
    _GENERIC_PREFIX = {'san', 'santa', 'fort', 'ft', 'saint', 'st', 'new',
                       'grand', 'long', 'lake', 'port', 'mount', 'mt',
                       'north', 'south', 'east', 'west', 'salt', 'kansas',
                       'oklahoma', 'los', 'las', 'el', 'la'}
    _STOP_AFTER = {'ka', 'ki', 'ke', 'ko', 'mein', 'hai', 'batao', 'bata',
                   'do', 'please', 'weather', 'mausam', 'temperature',
                   'detail', 'details', 'peak', 'rush', 'accidents',
                   'record', 'route', 'safest', 'safe', 'path', 'rasta',
                   'to', 'se', 'tak', 'from', 'in', 'at', 'of', 'the',
                   'today', 'now', 'predict', 'severity', 'compare',
                   'and', 'aur', 'then', 'phir', 'today', 'now', 'right',
                   'currently', 'current', 'kaisa', 'hai', 'mein', 'aaj'}

    def _place_mentions(self, low, fuzzy=False):
        """All place mentions in text order (v12 city-matching fix).

        Rules that keep the answered city == the asked city:
          * exact city names / short forms, longest match first, on word
            boundaries ("New York" beats fragments; "la" inside a word
            never matches);
          * a state qualifier right after a city ("Portland ME",
            "Seattle Washington", "Rochester NY") is attached to that
            city instead of becoming a second city, and if it disagrees
            with the hotspot record the record is dropped so the place
            geocodes as asked ("Columbia MO" is not Columbia SC);
          * fuzzy matching only for partial/misspelled SINGLE-word city
            names ("orlan", "houst", "chigago"), never for generic
            prefixes of multi-word names ("fort", "santa", "new"...),
            and never when another content word follows, which means
            the user named a different multi-word city.
        Returns [{pos, end, city, state, record|None, matched, kind}]
        with duplicate cities removed (first mention kept)."""
        hits = []
        taken = []  # (start, end) spans already claimed by longer matches

        def claim(start, end, city, state, kind):
            for a, b in taken:
                if start < b and end > a:
                    return False
            taken.append((start, end))
            hits.append({'pos': start, 'end': end, 'city': city,
                         'state': state,
                         'record': self._hotspot_by_name(city),
                         'matched': low[start:end], 'kind': kind})
            return True

        # longest names first so "New York" beats "York"-style fragments
        names = [(c['city'].lower(), c['city'], c['state'])
                 for c in self.cities]
        names += [(a, t[0], t[1]) for a, t in CITY_ALIASES.items()]
        for key, city, state in sorted(names, key=lambda x: -len(x[0])):
            for m in re.finditer(r'(?<![a-z0-9])' + re.escape(key) +
                                 r'(?![a-z0-9])', low):
                claim(m.start(), m.end(), city, state, 'exact')
        if fuzzy:
            self._fuzzy_mentions(low, claim, taken)
        hits.sort(key=lambda h: h['pos'])
        hits = self._attach_qualifiers(low, hits)
        out, seen = [], set()
        for h in hits:
            key = (h['city'].lower(), h['state'])
            if key not in seen:
                seen.add(key)
                out.append(h)
        return out

    def _fuzzy_mentions(self, low, claim, taken):
        tokens = [(m.group(0), m.start(), m.end())
                  for m in re.finditer(r'[a-z]+', low)]

        def overlaps(a, b):
            return any(a < y and b > x for x, y in taken)

        # misspelled multi-word names: "new yrok", "los angles"
        multi = [c for c in self.cities if ' ' in c['city']]
        for i in range(len(tokens) - 1):
            (t1, a, _), (t2, _, b) = tokens[i], tokens[i + 1]
            if overlaps(a, b) or t1 in _NO_FUZZY or t2 in _NO_FUZZY:
                continue
            phrase = t1 + ' ' + t2
            for c in multi:
                name = c['city'].lower()
                if name.split()[0] != t1:
                    continue
                if difflib.SequenceMatcher(None, phrase, name).ratio() >= 0.88:
                    claim(a, b, c['city'], c['state'], 'fuzzy')
                    break
        # partial / misspelled single-word names only
        single = [c for c in self.cities if ' ' not in c['city']]
        for i, (tok, a, b) in enumerate(tokens):
            if len(tok) < 4 or tok in _NO_FUZZY or overlaps(a, b):
                continue
            if tok in self._GENERIC_PREFIX:
                continue
            nxt = tokens[i + 1][0] if i + 1 < len(tokens) else None
            scored = []
            for c in single:
                name = c['city'].lower()
                if name.startswith(tok) and len(tok) < len(name):
                    # partial name ("orlan", "houst") - but if a content
                    # word follows, the user named a different multi-word
                    # place ("port arthur"), so do not claim it.
                    if nxt is not None and nxt not in self._STOP_AFTER \
                            and len(nxt) >= 3:
                        continue
                    scored.append((0.95, c))
                elif name[0] == tok[0] and abs(len(name) - len(tok)) <= 2:
                    r = difflib.SequenceMatcher(None, tok, name).ratio()
                    if r >= 0.86:
                        scored.append((r, c))
            if not scored:
                continue
            scored.sort(key=lambda x: -x[0])
            # ambiguous fuzzy match -> claim nothing; caller clarifies
            if len(scored) > 1 and scored[0][0] - scored[1][0] < 0.03:
                continue
            claim(a, b, scored[0][1]['city'], scored[0][1]['state'],
                  'fuzzy')

    def _attach_qualifiers(self, low, hits):
        """Attach a state/country qualifier written right after a city.

        "Portland ME" / "Columbia Missouri" / "Seattle Washington" /
        "Rochester NY": the qualifier belongs to the city before it. It
        must not become a second city (the old code turned "weather in
        Seattle Washington" into a Seattle->Washington route), and when
        it disagrees with the hotspot record, the record is dropped so
        the place is geocoded exactly as asked."""
        out = []
        for h in hits:
            if out:
                prev = out[-1]
                gap = low[prev['end']:h['pos']]
                matched = h['matched'].strip()
                code = None
                if matched in STATE_NAMES:
                    code = STATE_NAMES[matched]
                elif len(matched) == 2 and matched.upper() in STATE_CODES:
                    code = matched.upper()
                if code and re.fullmatch(r'[\s,]+', gap) and \
                        self._qualifier_tail_ok(low, h['end'], code):
                    self._apply_qualifier(prev, code)
                    continue
            out.append(h)
        for h in out:
            tail = low[h['end']:h['end'] + 24]
            m = re.match(r'[\s,]+([a-z]{2})(?![a-z0-9])', tail)
            if m and m.group(1).upper() in STATE_CODES and \
                    self._qualifier_tail_ok(low, h['end'] + m.end(),
                                            m.group(1).upper()):
                self._apply_qualifier(h, m.group(1).upper())
                continue
            for name in sorted(STATE_NAMES, key=len, reverse=True):
                if re.match(r'[\s,]+' + re.escape(name) + r'(?![a-z0-9])',
                            tail):
                    self._apply_qualifier(h, STATE_NAMES[name])
                    break
            else:
                m = re.match(r'[\s,]+(canada|uk|england|france|pakistan|'
                             r'india|australia|germany|italy|spain|'
                             r'mexico|brazil|japan|china)(?![a-z0-9])', tail)
                if m:
                    h['country'] = m.group(1)
                    h['record'] = None
        return out

    _AMBIGUOUS_CODES = {'IN', 'OR', 'ME', 'HI', 'OK', 'LA', 'PA', 'DE',
                        'MA', 'MI', 'MO', 'NE', 'OH', 'RI', 'SC', 'TN',
                        'VA', 'WA', 'WI', 'AL', 'AR', 'CO', 'CT', 'GA',
                        'IA', 'ID', 'IL', 'KS', 'KY', 'MD', 'MN', 'MS',
                        'MT', 'NC', 'ND', 'NH', 'NJ', 'NM', 'NV', 'NY',
                        'SD', 'TX', 'UT', 'VT', 'WV', 'WY', 'AK', 'AZ',
                        'CA', 'DC', 'FL'}

    @classmethod
    def _qualifier_tail_ok(cls, low, pos, code):
        # A 2-letter qualifier is only trusted at the end of the message
        # or before a stop word; mid-sentence it is probably a word
        # ("weather in miami in florida" must not become Miami, IN).
        rest = [t for t in re.findall(r'[a-z]+', low[pos:])
                if t not in cls._STOP_AFTER]
        return not rest

    @staticmethod
    def _apply_qualifier(h, code):
        h['qualified_state'] = code
        if h['record'] is not None and h['record']['state'] != code:
            h['record'] = None  # asked for a different state: geocode it
        h['state'] = code

    def _city_in(self, low):
        """Best known hotspot-city record mentioned (exact or short form)."""
        for h in self._place_mentions(low):
            if h['record'] is not None:
                return h['record']
        return None

    def _mention_in(self, low):
        mentions = self._place_mentions(low, fuzzy=True)
        return mentions[0] if mentions else None

    def _cities_in_order(self, low):
        return [h['record'] for h in self._place_mentions(low)
                if h['record'] is not None]


    @staticmethod
    def _place_of(city):
        return {'lat': city['lat'], 'lng': city['lng'], 'label': f'{city['city']}, {city['state']}'}

    def _best(self):
        m = self.metrics
        name = m.get('best_model', 'LightGBM (balanced)')
        return (name, (m.get('models') or {}).get(name, {}))

    def chat(self, message):
        raw = (message or '').strip()
        low = ' ' + re.sub('\\s+', ' ', raw.lower()).strip(' ?!.') + ' '
        lang = 'en'
        if not raw:
            return self._help(lang)
        if self._is_compare(low):
            return self._compare(low, lang)
        if self._is_weather(low) and not self._weather_is_route(low):
            return self._weather(raw, low, lang)
        route = self._parse_route(raw, low)
        if route:
            return self._do_route(route[0], route[1], low, lang)
        if self._is_weather(low):
            return self._weather(raw, low, lang)
        if self._is_predict(low):
            return self._predict(raw, low, lang)
        if self._is_hotspot(low):
            return self._hotspot(low, lang)
        if re.search('\\b(help|madad|commands?|kya kar sakte|what can you do)\\b', low):
            return self._help(lang)
        if re.search('\\b(agents?|agent list|kitne agents|how many agents)\\b', low):
            return self._agents(lang)
        if re.search('(balanced|plain).{0,40}(kyun|kyon|why|chuna|choose|selected|select)|(kyun|why).{0,40}(balanced|plain)', low):
            return self._why_balanced(lang)
        if re.search('\\bf1\\b.{0,50}(accuracy|kyun|why)|(accuracy).{0,50}(kyun|why|nahi|not)', low):
            return self._why_f1(lang)
        if re.search('(safest|safe route|best path|rasta).{0,60}(kaise|kaisay|decide|decided|choose|chuna|formula|score|kaam karta|how)', low) or re.search('how (does|is).{0,40}(safest|safe route|route).{0,30}(decide|chosen|work)', low):
            return self._how_route(lang)
        if re.search('\\b(limitations?|limits?|kamzori|kami|weakness|live traffic)\\b', low):
            return self._limits(lang)
        if re.search('\\b(dataset|data kahan|data kaha|kaggle|kitna data|how much data|rows|records)\\b', low):
            return self._dataset(lang)
        if re.search('\\b(pages?|features?|guide|use kaise|kaise use|how to use|options|kya kya hai)\\b', low):
            return self._pages(lang)
        if re.search('\\b(viva|teacher|exam|presentation)\\b', low):
            return self._viva(lang)
        if re.search('\\b(model|result|results|accuracy|f1|score|performance)\\b', low):
            return self._model(lang)
        if re.search('(project|accidentiq).{0,40}(detail|kya|what|about|batao|tell|explain|samjhao)|what is (this|the) project|ye project|is project', low):
            return self._overview(lang)
        if re.search('\\b(hi|hello|hey|salam|assalam|aoa)\\b', low):
            return {'intent': 'greeting', 'reply': "Hello! I am the ACCIDENTIQ Assistant. Ask me about the project, or give me a job - for example 'Miami to Orlando safest path' or 'predict severity at night in rain'. Type 'help' for everything I can do."}
        if re.search('\\b(thanks|thank you|shukriya|great|best|zabardast|well done)\\b', low):
            return {'intent': 'thanks', 'reply': 'You are welcome! Give me another job any time - a route, a prediction, live weather, or project details.'}
        return self._fallback(lang)

    def _overview(self, lang):
        m, h = (self.metrics, self.hotspots)
        name, best = self._best()
        total = h.get('total', m.get('dataset_rows_total', 7728394))
        reply = f"ACCIDENTIQ is a multi-agent ML system that learns from real US accidents. The dataset is Kaggle's US Accidents (2016-2023): {total:,} real accident records, 49 states, each labelled Severity 1 (smallest) to 4 (most dangerous).\n\nThe final model is {name}, trained on a {m.get('sample_size', 1500000):,}-row stratified sample (tested on {m.get('test_rows', 300000):,} rows). Its F1-macro is {best.get('f1_macro')} and accuracy {best.get('accuracy')}.\n\n{len(self.agent_defs)} agents work together: data loading, cleaning, feature engineering, training, evaluation, prediction, hotspots, safest route, live map - and me, the Chat Agent.\n\nYou can also give me jobs: 'Miami to Orlando safest path', 'predict severity at night in rain', 'which city is most dangerous?' - I will do the work myself."
        return {'intent': 'project_overview', 'reply': reply}

    def _agents(self, lang):
        lines = [f'- {a['name']}: {a['role']}' for a in self.agent_defs]
        head = f'There are {len(self.agent_defs)} agents, each a real backend module:\n'
        return {'intent': 'agents', 'reply': head + '\n'.join(lines)}

    def _model(self, lang):
        m = self.metrics
        name, best = self._best()
        models = m.get('models') or {}
        ranked = sorted(models.items(), key=lambda kv: -kv[1].get('f1_macro', 0))
        table = '\n'.join((f'- {n}: F1 {v.get('f1_macro')}, accuracy {v.get('accuracy')}' for n, v in ranked))
        pc = best.get('per_class_f1') or {}
        reply = f"Final model: {name}. It was trained on {m.get('sample_size', 1500000):,} real rows and tested on {m.get('test_rows', 300000):,} rows. Result: F1-macro {best.get('f1_macro')}, accuracy {best.get('accuracy')}. On the dangerous classes: Severity 3 F1 {pc.get('3')}, Severity 4 F1 {pc.get('4')} - that is this model's real strength.\n\n{len(models)} experiments competed, ranked by F1:\n{table}\n\nPlain LightGBM's F1 was higher by only 0.0008 but it almost never predicted Severity 4, so the balanced model was chosen deliberately. The full table is on the Training Lab page."
        return {'intent': 'model_results', 'reply': reply, 'action': {'type': 'page', 'page': 'training'}}

    def _why_balanced(self, lang):
        note = self.metrics.get('selection_note', '')
        reply = "The balanced LightGBM was chosen deliberately: plain LightGBM's F1-macro was higher by only 0.0008 (0.3535 vs 0.3527), but it almost never predicted the most dangerous class (Severity 4 F1 just 0.0414). The balanced model detects Severity 4 at F1 0.1683 and Severity 3 at 0.5041 - and catching dangerous accidents is the whole point of a safety system. This choice is documented in the report and the Training Lab, not a metric error."
        if note:
            reply += f'\n\n(Recorded note: {note})'
        return {'intent': 'why_balanced', 'reply': reply}

    def _why_f1(self, lang):
        h = self.hotspots
        dist = h.get('severity_distribution') or {}
        total = h.get('total') or sum(dist.values()) or 1
        sev2 = round(100.0 * dist.get('2', 0) / total, 1)
        reply = f"Accuracy alone would cheat: about {sev2}% of real accidents are Severity 2, so a model that always answers 'Severity 2' looks accurate while never catching a dangerous accident. F1-macro gives every severity class equal weight, so the models competed on F1-macro."
        return {'intent': 'why_f1', 'reply': reply}

    def _how_route(self, lang):
        reply = "The safest path is decided like this: first, 2-3 real driving routes are built on real roads (OSRM routing). Each route is then scored - 70% real accident history (2016-2023) sampled along the actual route, plus 30% our trained model's expected severity under the live weather and your travel hour. The lowest-risk route gets the SAFEST PATH badge.\n\nOne honest limit: live traffic is not included - that needs a paid API key, and we do not fake it. What is live: the map, the roads, the routes and the weather."
        return {'intent': 'how_safest_path', 'reply': reply, 'action': {'type': 'page', 'page': 'map'}}

    def _limits(self, lang):
        reply = "The project's honest limits:\n- No live traffic (that needs a paid API key) - the safety score uses real accident history + live weather.\n- The live map, address search, routing and weather need internet; the Offline Map is the no-internet backup.\n- The model was trained on a 1.5 million-row sample, not all 7.7 million rows.\n- Severity 2 dominates the data, so F1 is moderate - that is the data's real difficulty, stated openly.\n- I (the Chat Agent) am a built-in intent engine, not an LLM - I understand a documented set of commands, and every answer comes from the real data."
        return {'intent': 'limitations', 'reply': reply}

    def _dataset(self, lang):
        m, h = (self.metrics, self.hotspots)
        dist = h.get('severity_distribution') or {}
        total = h.get('total', m.get('dataset_rows_total', 7728394))
        top_state = max((h.get('by_state_top10') or {'CA': 0}).items(), key=lambda kv: kv[1], default=('CA', 0))
        top_city = max(self.cities, key=lambda c: c['total'], default=None)
        dist_txt = ', '.join((f'Severity {k}: {v:,}' for k, v in sorted(dist.items())))
        reply = f"The dataset is Kaggle's US Accidents (2016-2023) by Sobhan Moosavi: {total:,} real accident records across 49 states.\nSeverity distribution: {dist_txt}. Serious (3+4) accidents are {h.get('severe_pct')}% of the total.\nThe state with the most accidents is {top_state[0]} ({top_state[1]:,})" + (f' and the city is {top_city['city']}, {top_city['state']} ({top_city['total']:,}).' if top_city else '.') + f'\nThe model trained on a {m.get('sample_size', 1500000):,}-row stratified sample; the map hotspots were computed from all 7.7 million rows.'
        return {'intent': 'dataset', 'reply': reply, 'action': {'type': 'page', 'page': 'dataset'}}

    def _pages(self, lang):
        reply = 'The app has these pages:\n- Command Center: the agent network and headline numbers\n- Training Lab: the 9-model table, confusion matrix, retraining\n- Predict Severity: pick a scenario from dropdowns and get a severity prediction with reasons; scenario compare lives here too\n- Hotspots & Insights: top states/cities, hour and weather charts\n- Map & Safe Route: live street map, red danger zones, the SAFEST PATH among real road routes, live weather; offline backup too\n- Dataset: where the data came from and file status\nAnd I am on every page, bottom-right - type a job and I will do it myself.'
        return {'intent': 'pages_guide', 'reply': reply}

    def _viva(self, lang):
        reply = "Viva-ready answers are in docs/VIVA-PREP.docx - 25 questions with answers, plus 1-minute and 30-second explanation scripts. The three most important:\n1) Why F1, not accuracy? About 80% of accidents are Severity 2, so accuracy would cheat.\n2) Why the balanced model? Plain LightGBM's F1 was higher by only 0.0008 but it almost never caught Severity 4.\n3) Is the map live? The map, routes and weather are live; the safety score comes from real accident history; live traffic needs a paid key, so it is honestly excluded.\nAsk me any specific viva question here and I will answer it."
        return {'intent': 'viva_help', 'reply': reply}

    def _help(self, lang):
        reply = ("Here is what I can do - just type it and I will do the work:\n"
                 "- 'What is this project?' / 'model results'\n"
                 "- 'Miami to Orlando safest path' (any two places)\n"
                 "- Short city forms work: 'LA to SF safest path', "
                 "'route MIA to ORL', 'NYC to BOS route'\n"
                 "- 'Predict severity at night in rain in PA'\n"
                 "- 'Compare day and night rain'\n"
                 "- 'Which city is most dangerous?' / 'Miami details'\n"
                 "- 'Weather in Miami' (live weather)\n"
                 "- 'How many agents?' / 'dataset details' / 'viva help'\n"
                 "Roman Urdu commands are understood too, and I always "
                 "reply in English.")
        return {'intent': 'help', 'reply': reply}

    def _fallback(self, lang):
        reply = ("That is outside what I understand - I am a built-in chat "
                 "agent, not an LLM, so I only understand the commands I was "
                 "built for. But I can do these right away:\n"
                 "- 'What is this project?' or 'model results'\n"
                 "- 'Miami to Orlando safest path' (short forms work: "
                 "'LA to SF', 'route MIA to ORL')\n"
                 "- 'Predict severity at night in rain'\n"
                 "- 'Which city is most dangerous?'\n"
                 "- 'Weather in Miami'\n"
                 "Type 'help' for the full list.")
        return {'intent': 'fallback', 'reply': reply}

    @staticmethod
    def _is_compare(low):
        return bool(re.search('\\b(compare|muqabla|muqabla karo|comparison)\\b', low))

    def _parse_route(self, raw, low):
        """Return (from_phrase, to_phrase) or None.

        Forgiving on purpose (v8): short forms and airport codes
        ("LA se SF", "route MIA to ORL"), missing separators
        ("Miami Orlando route", "safest path Miami Orlando"), and the
        classic "X se Y" / "X to Y" free-text forms all work."""
        text = low.strip()
        text = re.sub(r'^(aur|ab|and|now|phir)\s+', '', text)
        has_route_word = bool(re.search(
            r'\b(safest|safe|best path|route|rasta|rastay|path|jana|jaana|'
            r'travel|drive|directions?)\b', text))
        mentions = self._place_mentions(' ' + text + ' ', fuzzy=True)
        if len(mentions) >= 2:
            between = text[mentions[0]['pos']:mentions[1]['pos']]
            has_separator = bool(re.search(r'\b(se|to|tak|towards?)\b|[-\u2013\u2014>]',
                                           between))
            only_places = len(re.findall(r'[a-z]+', text)) <= 6
            if has_route_word or has_separator or only_places:
                a, b = mentions[0], mentions[1]
                return (a['city'] + ', ' + a['state'],
                        b['city'] + ', ' + b['state'])
        patterns = [
            r'^(.+?)\s+se\s+(.+?)(?:\s+tak)?(?:\s+(?:safest|safe|best|path|route|'
            r'rasta|rastay|batao|bata|do|chahiye|jana|jaana|travel|drive|'
            r'ka rasta|ki route).*)?$',
            r'^(?:from\s+)?(.+?)\s+to\s+(.+?)(?:\s+(?:safest|safe|best|path|'
            r'route|please|travel|drive).*)?$',
            r'^(.+?)\s*[-\u2013\u2014>]+\s*(.+?)(?:\s+(?:safest|safe|best|path|route|rasta).*)?$',
        ]
        for i, pat in enumerate(patterns):
            m = re.match(pat, text)
            if not m:
                continue
            a, b = m.group(1).strip(' ,'), m.group(2).strip(' ,')
            a = re.sub(r'^(safest path|safe route|best path|route|rasta|'
                       r'mujhe|muje|please|find|show|batao)\s+', '', a)
            a = re.sub(r'\s+(ka|ki|ke)$', '', a)
            b = re.sub(r'\s+(tak|batao|bata|do|please)$', '', b)
            if not a or not b or a == b:
                continue
            known = (self._place_mentions(' ' + a + ' ', fuzzy=True) or
                     self._place_mentions(' ' + b + ' ', fuzzy=True))
            if known or has_route_word or i == 2:
                if len(a) <= 60 and len(b) <= 60:
                    return a, b
        return None

    def _geocode_checked(self, query, expect_tokens):
        """Geocode and verify the result really is the asked place.

        Nominatim's first hit for a vague phrase can be a different
        place; if its label shares no significant word with the query,
        return None so the caller asks for clarification instead of
        silently answering for the wrong city (v12)."""
        results = self.live.geocode(query)
        for r in results or []:
            label = r.get('label') or ''
            words = set(re.findall(r'[a-z]+', label.lower()))
            if any(t in words for t in expect_tokens):
                short = ', '.join(x.strip() for x in label.split(',')[:2])
                return {'lat': r['lat'], 'lng': r['lng'],
                        'label': short or label}
        return None

    def _resolve_mention(self, h):
        if h['record'] is not None:
            return self._place_of(h['record'])
        # v13: known city -> built-in coordinates, no geocode wait.
        # Only when the asked state/country matches the known one, so
        # "Portland, ME" style qualifiers still geocode as asked.
        _key = (h['city'], h.get('country', '').title() or h['state'])
        _known = CITY_COORDS.get(_key)
        if _known and not h.get('qualifier_mismatch'):
            return {'lat': _known[0], 'lng': _known[1],
                    'label': h['city'] + ', ' + _key[1]}
        query = h['city'] + ', ' + h['state']
        if h.get('country'):
            query = h['city'] + ', ' + h['country']
        place = self._geocode_checked(
            query, [t for t in re.findall(r'[a-z]+', h['city'].lower())
                    if len(t) >= 3])
        if place:
            # name the city the user asked for, with its state/country
            place['label'] = (h['city'] + ', ' +
                              (h.get('country', '').title() or h['state']))
        return place

    def _resolve_place(self, phrase):
        mentions = self._place_mentions(' ' + phrase.lower() + ' ',
                                        fuzzy=True)
        if mentions:
            return self._resolve_mention(mentions[0])
        tokens = [t for t in re.findall(r'[a-z]+', phrase.lower())
                  if len(t) >= 3]
        return self._geocode_checked(phrase, tokens)

    def _do_route(self, from_phrase, to_phrase, low, lang):
        hour = self._parse_hour(low)
        if hour is None:
            hour = datetime.now().hour
        try:
            # v13: resolve both places in parallel (geocode waits overlap)
            from concurrent.futures import ThreadPoolExecutor
            with ThreadPoolExecutor(max_workers=2) as pool:
                _f = pool.submit(self._resolve_place, from_phrase)
                _t = pool.submit(self._resolve_place, to_phrase)
                frm, to = _f.result(), _t.result()
        except LiveServiceError as e:
            return {'intent': 'route', 'reply': f'Live routing needs internet and the map service could not be reached. ({e}) The Offline Map backup is on the Map page.'}
        if not frm or not to:
            missing = from_phrase if not frm else to_phrase
            return {'intent': 'route', 'reply': f"I could not find the place '{missing}'. Try a clear city name, for example 'Miami to Orlando safest path'."}
        try:
            out = self.live.live_route(frm, to, hour=hour)
        except LiveServiceError as e:
            return {'intent': 'route', 'reply': f'The route could not be built: {e} Check your internet and try again, or use the Offline Map on the Map page.'}
        self.ctx['last_route'] = {'from': frm, 'to': to}
        routes = out['routes']
        safest = next((r for r in routes if r['is_safest']))
        w = safest.get('live_weather') or {}
        weather_txt = ''
        if w:
            weather_txt = f' Live weather on the route: {w['condition']}, {w['temperature_f']}°F, visibility {w['visibility_mi']} miles.'
        reply = f'Done - I found {len(routes)} real road route(s) from {frm['label']} to {to['label']}. SAFEST PATH: {safest['distance_km']} km ({safest['distance_miles']} miles), about {fmt_duration(safest['duration_min'])}, risk {safest['risk_level']} (score {safest['risk_score']}).{weather_txt} All routes are drawn on the Map page - the glowing cyan one is safest. Remember: the safety score uses real accident history (2016-2023) + live weather; live traffic is not included.'
        log_line(self.logs, self.name, f'Chat route {frm['label']} -> {to['label']}: safest {safest['distance_km']} km risk {safest['risk_score']}')
        return {'intent': 'route', 'reply': reply, 'action': {'type': 'route', 'page': 'map', 'from': frm, 'to': to, 'hour': hour, 'route': out}}

    @staticmethod
    def _is_predict(low):
        return bool(re.search('\\b(predict|prediction|severity|serious hoga|kitna serious|accident hoga|risk batao|predict karo)\\b', low)) or bool(re.search('\\b(raat|barish|dhund|night|rain|fog)\\b.{0,40}\\b(karo|batao|hoga|severity)\\b', low))

    @staticmethod
    def _parse_hour(low):
        m = re.search('\\b(\\d{1,2})\\s*(am|pm)\\b', low)
        if m:
            h = int(m.group(1)) % 12
            return h + 12 if m.group(2) == 'pm' else h
        m = re.search('\\b(\\d{1,2})\\s*(baje|bajay|bajey)\\b', low)
        if m:
            h = int(m.group(1)) % 12
            if re.search('\\b(shaam|sham|raat|dopahar)\\b', low):
                h += 12
            return h
        if re.search('\\b(rush hour|rush)\\b', low):
            return 17
        if re.search('\\b(raat|night|midnight|aadhi raat)\\b', low):
            return 0
        if re.search('\\b(subah|morning)\\b', low):
            return 8
        if re.search('\\b(dopahar|midday|noon)\\b', low):
            return 12
        if re.search('\\b(shaam|sham|evening)\\b', low):
            return 17
        if re.search('\\b(din|daytime|day)\\b', low):
            return 13
        return None

    def _parse_scenario(self, raw, low, base=None):
        """Build a Predict-form scenario dict from words. Defaults match the
        form defaults; recognised words override them."""
        inp = dict(base) if base else {'state': 'CA', 'weather_condition': 'Fair', 'temperature': 70, 'visibility': 10, 'precipitation': 0, 'wind_speed': 10, 'humidity': 50, 'pressure': 29.9, 'hour': 17, 'weekday': 5, 'sunrise_sunset': 'Day', 'crossing': False, 'junction': True, 'traffic_signal': False}
        hour = self._parse_hour(low)
        if hour is not None:
            inp['hour'] = hour
            inp['sunrise_sunset'] = 'Night' if hour >= 20 or hour <= 5 else 'Day'
        if re.search('\\b(raat|night)\\b', low):
            inp['sunrise_sunset'] = 'Night'
            if hour is None:
                inp['hour'] = 0
        if re.search('\\b(din|daytime)\\b', low) and (not re.search('\\b(raat|night)\\b', low)):
            inp['sunrise_sunset'] = 'Day'
            if hour is None:
                inp['hour'] = 13
        if re.search('\\b(barish|rain|raining|barsaat)\\b', low):
            inp.update(weather_condition='Light Rain', precipitation=0.5, visibility=2, humidity=80, temperature=50, pressure=29.5)
        if re.search('\\b(dhund|fog|foggy)\\b', low):
            inp.update(weather_condition='Other', visibility=0.5, humidity=90)
        if re.search('\\b(barf|snow|snowing)\\b', low):
            inp.update(weather_condition='Light Snow', temperature=30, precipitation=0.1, visibility=2)
        if re.search('\\b(saaf|clear|sunny|dhoop)\\b', low):
            inp.update(weather_condition='Clear', precipitation=0, visibility=10)
        if re.search('visibility (kam|low)|kam visibility|low visibility', low):
            inp['visibility'] = 1.5
        if re.search('visibility (zyada|zada|high|clear)|zyada visibility', low):
            inp['visibility'] = 10
        if re.search('\\b(junction|chowk)\\b', low):
            inp['junction'] = not bool(re.search('(no|nahi|without)\\s+(junction|chowk)', low))
        if re.search('\\b(signal|traffic signal)\\b', low):
            inp['traffic_signal'] = not bool(re.search('(no|nahi|without)\\s+.*signal', low))
        if re.search('\\b(crossing)\\b', low):
            inp['crossing'] = not bool(re.search('(no|nahi|without)\\s+crossing', low))
        if re.search('\\b(tez hawa|strong wind|storm|toofan)\\b', low):
            inp['wind_speed'] = 30
        if re.search('\\b(garmi|hot|garam)\\b', low):
            inp['temperature'] = 90
        if re.search('\\b(sardi|cold|thand)\\b', low):
            inp['temperature'] = 30
        mention = self._mention_in(low)
        if mention:
            inp['state'] = mention['state']
            if mention['record'] is not None:
                inp['lat'] = mention['record']['lat']
                inp['lng'] = mention['record']['lng']
        elif re.search('\\bwashington state\\b', low):
            inp['state'] = 'WA'
        else:
            for name, code in sorted(STATE_NAMES.items(),
                                     key=lambda kv: -len(kv[0])):
                if re.search('\\b' + re.escape(name) + '\\b', low):
                    inp['state'] = code
                    break
            else:
                for tok in re.findall('\\b[A-Z]{2}\\b', raw):
                    if tok in STATE_CODES:
                        inp['state'] = tok
                        break
        return inp

    def _predict_reply(self, inp, pred, lang):
        sev = pred['severity']
        probs = pred.get('probabilities') or {}
        top = max(probs.items(), key=lambda kv: kv[1]) if probs else None
        reasons = '; '.join(pred.get('reasons') or [])
        reply = f'Prediction done: Severity {sev} - {pred['risk_level']} Risk ({SEV_PLAIN[sev]}). {SEV_MEANING[sev]}'
        if top:
            reply += f' The model is most confident about Severity {top[0]} ({round(top[1] * 100)}%).'
        if reasons:
            reply += f' Why: {reasons}.'
        reply += ' I filled the Predict page form and showed the full result there.'
        return reply

    def _predict(self, raw, low, lang):
        base = None
        if re.search('\\b(ab|aur|now|phir)\\b', low) and self.ctx.get('last_predict'):
            base = dict(self.ctx['last_predict'])
        inp = self._parse_scenario(raw, low, base=base)
        try:
            pred = self.predictor.predict(inp)
        except Exception as e:
            return {'intent': 'predict', 'reply': f'The prediction could not run: {e}'}
        self.ctx['last_predict'] = inp
        form = {k: inp[k] for k in ('state', 'weather_condition', 'temperature', 'visibility', 'precipitation', 'wind_speed', 'humidity', 'pressure', 'hour', 'weekday', 'sunrise_sunset', 'crossing', 'junction', 'traffic_signal')}
        log_line(self.logs, self.name, f'Chat predict -> Severity {pred['severity']} ({pred['risk_level']})')
        return {'intent': 'predict', 'reply': self._predict_reply(inp, pred, lang), 'action': {'type': 'predict', 'page': 'predict', 'input': form, 'prediction': pred}}

    def _compare(self, low, lang):
        a = self._parse_scenario('', ' din clear ', base=None)
        a.update(hour=17, sunrise_sunset='Day')
        b = self._parse_scenario('', ' raat barish junction ', base=None)
        b.update(state='PA', visibility=1.5, wind_speed=15)
        mention = self._mention_in(low)
        if mention:
            a['state'] = b['state'] = mention['state']
        try:
            pa, pb = (self.predictor.predict(a), self.predictor.predict(b))
        except Exception as e:
            return {'intent': 'compare', 'reply': f'The comparison could not run: {e}'}

        def expected(p):
            probs = p.get('probabilities') or {}
            return sum((int(k) * v for k, v in probs.items())) if probs else p['severity']
        ea, eb = (expected(pa), expected(pb))
        if abs(ea - eb) < 0.05:
            verdict = 'Both scenarios look about equally dangerous to the model.'
        elif eb > ea:
            verdict = 'Scenario B (night + rain) is more dangerous - mainly because of night time, rain, low visibility and a junction.'
        else:
            verdict = 'Scenario A (day) came out more dangerous.'
        reply = f'Compared: Scenario A (day, clear) = Severity {pa['severity']} ({pa['risk_level']} Risk), Scenario B (night, rain) = Severity {pb['severity']} ({pb['risk_level']} Risk). {verdict} Both are shown side by side on the Predict page.'
        keys = ('state', 'weather_condition', 'temperature', 'visibility', 'precipitation', 'wind_speed', 'humidity', 'pressure', 'hour', 'weekday', 'sunrise_sunset', 'crossing', 'junction', 'traffic_signal')
        return {'intent': 'compare', 'reply': reply, 'action': {'type': 'compare', 'page': 'predict', 'inputs': {'a': {k: a[k] for k in keys}, 'b': {k: b[k] for k in keys}}, 'predictions': {'a': pa, 'b': pb}, 'verdict': verdict}}

    def _is_hotspot(self, low):
        if re.search('(khatarnak|dangerous|hotspot|peak hour|rush hour|accidents kitne|kitne accidents|most accidents|sab se zyada accidents)', low):
            return True
        return bool(self._mention_in(low)) and bool(
            re.search('\\b(detail|details|peak|rush|accidents|record)\\b',
                      low))

    def _city_reply(self, c, lang):
        danger = 'Most dangerous' if c['severe_pct'] >= 25 else 'Dangerous' if c['severe_pct'] >= 19 else 'Medium' if c['severe_pct'] >= 13 else 'Lower'
        return f'{c['city']}, {c['state']} real record (2016-2023): {c['total']:,} total accidents, {c['severe']:,} serious (Severity 3+4, {c['severe_pct']}%) - danger level {danger}. Its most dangerous (rush peak) hour is {fmt_hour(c['peak_hour'])} with {c.get('peak_hour_count', 0):,} accidents in that hour. I highlighted the city on the map.'

    def _hotspot(self, low, lang):
        mention = self._mention_in(low)
        city = mention['record'] if mention else None
        if mention and city is None and re.search(
                '\\b(detail|details|peak|rush|accidents|record)\\b', low):
            return {'intent': 'hotspot_unknown_city', 'reply':
                    f"{mention['city']}, {mention['state']} is not one of "
                    f"the {len(self.cities)} hotspot cities computed from "
                    'the full dataset, so I have no accident record for '
                    'it and I will not show another city in its place. '
                    'Ask me its live weather or a safest route instead, '
                    'or type a hotspot city like Miami or Chicago.'}
        wants_most = bool(re.search('(sab se|sabse|most|top|zyada|zada|khatarnak|dangerous)', low))
        if re.search('\\b(state|riyasat)\\b', low) and wants_most and (not city):
            by_state = self.hotspots.get('by_state_top10') or {}
            if by_state:
                st, n = max(by_state.items(), key=lambda kv: kv[1])
                sev = (self.hotspots.get('state_severe_pct') or {}).get(st)
                reply = f'The state with the most accidents is {st}: {n:,} accidents (2016-2023)' + (f', serious share {sev}%.' if sev else '.')
                return {'intent': 'hotspot_state', 'reply': reply, 'action': {'type': 'page', 'page': 'hotspots'}}
        if city and (not (wants_most and re.search('(konsa|which|kaun)', low))):
            self.ctx['last_city'] = city
            return {'intent': 'hotspot_city', 'reply': self._city_reply(city, lang), 'action': {'type': 'hotspot', 'page': 'map', 'city': city}}
        if self.cities:
            if re.search('(kitne accidents|most accidents|sab se zyada accidents|total accidents)', low):
                c = max(self.cities, key=lambda x: x['total'])
                head = f'The city with the most accidents is {c['city']}, {c['state']}.\n'
            else:
                c = max(self.cities, key=lambda x: x['severe_pct'])
                top_total = max(self.cities, key=lambda x: x['total'])
                head = f'By serious-accident share, the most dangerous city is {c['city']}, {c['state']} - {c['severe_pct']}% of its accidents are serious (Severity 3+4). (The most accidents overall are in {top_total['city']}: {top_total['total']:,}, but with a lower serious share.)\n'
            self.ctx['last_city'] = c
            return {'intent': 'hotspot_most_dangerous', 'reply': head + self._city_reply(c, lang), 'action': {'type': 'hotspot', 'page': 'map', 'city': c}}
        return self._fallback(lang)

    def _weather_is_route(self, low):
        # "Miami to Orlando weather" / "Miami se Orlando mausam" is a route
        # request that mentions weather, not a weather question.
        mentions = self._place_mentions(low, fuzzy=True)
        if len(mentions) < 2:
            return False
        between = low[mentions[0]['end']:mentions[1]['pos']]
        return bool(re.search(r'\b(se|to|tak|towards?)\b|[-\u2013\u2014>]',
                              between))

    @staticmethod
    def _is_weather(low):
        return bool(re.search('\\b(mausam|weather|temperature|garmi|sardi)\\b', low)) and (not re.search('\\b(predict|severity|route|rasta|safest)\\b', low))

    _WEATHER_STOP = {
        'mausam', 'weather', 'temperature', 'batao', 'bata', 'do', 'ka',
        'ki', 'ke', 'ko', 'in', 'at', 'of', 'the', 'current', 'live',
        'abhi', 'kaisa', 'kaisi', 'hai', 'mein', 'aaj', 'kal', 'please',
        'tell', 'me', 'what', 'whats', 'how', 'hows', 'is', 'right',
        'now', 'today', 'tonight', 'tomorrow', 'garmi', 'sardi', 'kitni',
        'kitna', 'check', 'show', 'give', 'find', 'for', 'and', 'aur',
        'winter', 'summer', 'spring', 'autumn', 'fall', 'morning',
        'evening', 'afternoon', 'night', 'raat', 'din', 'subah', 'shaam',
    }

    def _weather(self, raw, low, lang):
        """Live weather for exactly the city the user asked about (v12).

        The asked city always wins over conversation context. Two
        different cities, a bare state, or a place that cannot be
        verified get an honest clarification naming what was
        understood - never a silent answer for a different city."""
        m_state = re.search(
            r'\b(washington|new york|kansas|oklahoma) state\b', low)
        if m_state:
            return {'intent': 'weather_clarify', 'reply':
                    f'"{m_state.group(1).title()} State" is a whole '
                    'state, and weather changes from city to city inside '
                    'it. Which city should I check?'}
        mentions = self._place_mentions(low, fuzzy=True)
        distinct = []
        for h in mentions:
            if (h['city'], h['state']) not in [(d['city'], d['state'])
                                               for d in distinct]:
                distinct.append(h)
        place = None
        if len(distinct) > 1:
            names = ' and '.join(f"{h['city']}, {h['state']}"
                                 for h in distinct[:3])
            return {'intent': 'weather_clarify', 'reply':
                    f'You mentioned more than one city ({names}). '
                    'Ask me one city at a time, for example '
                    f'"weather in {distinct[0]["city"]}".'}
        if distinct:
            h0 = distinct[0]
            before = re.findall(r'[a-z]+', low[:h0['pos']])
            prev = before[-1] if before else None
            if prev and prev not in self._WEATHER_STOP and \
                    prev not in self._STOP_AFTER and \
                    prev not in ('north', 'south', 'east', 'west',
                                 'downtown', 'central', 'upper', 'lower',
                                 'greater', 'inner', 'outer') and \
                    ' ' not in h0['matched'].strip():
                phrase = prev + ' ' + h0['matched'].strip()
                try:
                    place = self._geocode_checked(
                        phrase, [prev, h0['matched'].strip()])
                except LiveServiceError:
                    place = None
                if place is None:
                    return {'intent': 'weather_clarify', 'reply':
                            f'I could not find a place called '
                            f'"{phrase.title()}". Check the spelling, or '
                            'add the state.'}
                distinct = []
            else:
                try:
                    place = self._resolve_mention(distinct[0])
                except LiveServiceError:
                    place = None
            if distinct and place is None:
                h = distinct[0]
                return {'intent': 'weather_clarify', 'reply':
                        f"I understood {h['city']}, {h['state']}, but I "
                        'could not verify that place on the map service. '
                        'Check your internet, or type the full city name.'}
        if place is None:
            phrase = ' '.join(t for t in re.findall(r"[a-z']+", low)
                              if t not in self._WEATHER_STOP)
            phrase = phrase.strip(" ,'")
            if not phrase or len(phrase) < 3:
                return {'intent': 'weather_clarify', 'reply':
                        'Weather for which city? Type the name or its '
                        'short form, for example "weather in Miami" or '
                        '"MIA weather".'}
            if phrase in self._GENERIC_PREFIX or phrase in (
                    'santa', 'saint', 'fort', 'grand', 'long', 'lake',
                    'port', 'mount', 'new'):
                return {'intent': 'weather_clarify', 'reply':
                        f'"{phrase.title()}" alone is not a full city '
                        'name. Which city do you mean - for example '
                        '"weather in Santa Fe" or "weather in Fort Worth"?'}
            if phrase in STATE_NAMES or \
                    (len(phrase) == 2 and phrase.upper() in STATE_CODES):
                return {'intent': 'weather_clarify', 'reply':
                        f'"{phrase.title()}" is a state, and weather '
                        'changes from city to city inside it. Which city '
                        'should I check? For example "weather in Miami".'}
            try:
                place = self._resolve_place(phrase)
            except LiveServiceError:
                place = None
            if place is None:
                return {'intent': 'weather_clarify', 'reply':
                        f'I could not find a place called "{phrase}". '
                        'Check the spelling, or add the state - for '
                        'example "weather in Portland, ME".'}
        w = self.live.live_weather(place['lat'], place['lng'])
        if not w:
            return {'intent': 'weather', 'reply':
                    f"Live weather for {place['label']} is unavailable "
                    'right now - check your internet and try again.'}
        self.ctx['last_city_label'] = place['label']
        reply = (f"Live weather in {place['label']} right now "
                 f"(Open-Meteo): {w['condition']}, "
                 f"{w['temperature_f']}\u00b0F ({w['temperature_c']}"
                 f"\u00b0C), visibility {w['visibility_mi']} miles, "
                 f"wind {w['wind_mph']} mph, humidity {w['humidity']}%, "
                 f"precipitation {w['precipitation_mm']} mm.")
        return {'intent': 'weather', 'reply': reply}
