"""Who the jobs are for, and how listings are judged.

Sebastian: third-year BBA student at BI (graduates 2027), shipping
specialisation, Python/data skills, retail and event work experience, lives
in Nesodden (commutes to Oslo). Looks for internships, student and part-time
jobs, trainee/graduate and junior roles in business, shipping, logistics,
supply chain, procurement and finance. Part-time service jobs only count
inside Oslo/Akershus.

Everything here is a rule of thumb. Nothing is a guarantee of eligibility.
"""
import re

FLAGS = re.IGNORECASE | re.UNICODE

# Titles that are never a fit (seniority, other professions, academia).
EXCLUDE = re.compile(
    r"senior|\bsr\.?\b|leder|leiar|direktør|sjef\b|sjef[a-zæøå]|\bhead of|\bchief|manager|director|\bvp\b|partner\b"
    r"|professor|postdok|stipendiat|\bphd\b|ph\.d|forsker|researcher|lektor|lærer|teacher|pedagog|barnehage"
    r"|sykepleie|helsefag|helsearbeider|vernepleie|\blege\b|legevakt|psykolog|tannhels|tannlege|fysioterap|ergoterap|jordmor|omsorg|miljøterap|miljøarbeid"
    r"|jurist|advokat|lawyer|ingeniør|engineer|elektriker|elektrikar|montør|tømrer|snekker|betong|\bbygg(?!evare|makker)|anlegg|maskinfører|mekaniker|sveiser|rørlegger"
    r"|kokk\b|servitør|renhold|vaskeri|sjåfør|driver\b|vekter|security officer|politi|\bpst\b|etterretning|fengsel|kriminalomsorg|barnevern|sosialhjelp"
    r"|prest|kirke|organist|musikk|filmkonsulent|kunstner|kunstfag|bibliotek|utvikler|developer|arkitekt|spesialrådgiver|fagansvarlig|fagleder|overlege|spesialist i"
    r"|lærling|apprentice|ansvarlig|\blead\b|\blede\b|kaptein|styrmann|matros|maskinist|cabin crew|kabinansatt|flyvert"
    r"|medisin|jusstudent|psykologistudent|farmasi|pleie|nattevakt|\bnatt\b|\bbolig|ferievikar|sommarvikar|sommervikariat|tilkalling"
    r"|roofer|taktekker|gjeldsrådgiv|sales advisor|service advisor|sales & service|kunderådgiver|erfaren|genetikk|tekniker|elint|signalanalyse|sikkerhet|security|\bsoc\b|cyber|beredskap|\bhr\b|hr-|personalrådgiver|guide\b|museum|museene|design",
    FLAGS,
)

CATEGORIES = [
    ("Shipping", re.compile(r"shipping|chartering|befrakt|shipbrok|skipsmegl|maritim|rederi|vessel|\bport\b|havnelogistikk|havneterminal|offshore logistics", FLAGS)),
    ("Supply chain", re.compile(r"supply chain|forsyningskjede|forsyningsplanlegg|demand plan|supply plan|planlegger|\bplanner|vareforsyning|s&op", FLAGS)),
    ("Logistics", re.compile(r"logisti|lagerkoordinator|transportkoordinator|transportplanlegger|\bspedi|freight|forwarding|disponent|tolldeklarant|\btoll\b|customs|ordremedarbeider|ordrekoordinator|order (management|coordinator)|eksportkoordinator|importkoordinator", FLAGS)),
    ("Procurement", re.compile(r"innkjøp|procurement|purchas|\bbuyer|sourcing|anskaffels", FLAGS)),
    ("Finance", re.compile(r"controller|økonom\b|økonomimedarbeider|økonomikonsulent|økonomiassistent|økonomirådgiver|økonomitrainee|regnskap|accountant|accounting|finans|finance|treasury|fakturering|invoic|lønnsmedarbeider|payroll|revisor|audit|analytiker|analyst|investment|equity", FLAGS)),
    ("Business", re.compile(r"trainee|graduate|nyutdannet|junior|business|forretning|commercial|kommersiell|operations (analyst|coordinator|associate|trainee|executive|assistant)|prosjektkoordinator|project coordinator|markedskoordinator|salgskoordinator|salgskonsulent|inside sales|sales (executive|representative|associate|coordinator)|key account|account executive|forretningsutvikl|data analyst|bi-analytiker|kundekoordinator|juniorkonsulent|junior consultant|business consultant|forretningskonsulent|administrasjonsmedarbeider|kontormedarbeider|administrative assistant|office assistant|studentmedarbeider", FLAGS)),
]

STUDENT = re.compile(r"student|internship|\bintern\b|praktikant|praksisplass|sommerjobb|sommerstudent|summer (job|intern|student|internship)|deltid|part[- ]time|helgejobb|ekstrahjelp|trainee|graduate|nyutdannet", FLAGS)
SERVICE = re.compile(r"butikk|kassa|kasse|salgsmedarbeider|servicemedarbeider|kundeservice|kundebehandler|customer service|kundesenter|lagermedarbeider|lagerarbeider|lageransatt|terminalarbeider|plukker|ekstrahjelp|helgejobb|resepsjon|receptionist|butikkmedarbeider|varehus|dekkskift|dekkmontør", FLAGS)

# Broad titles that only count when the advert text shows a business subject.
GENERIC_TITLE = re.compile(r"konsulent|rådgiver|advisor|consultant|strategi|strategy|saksbehandler", FLAGS)
# The subject must be in the title itself: advert bodies mention "økonomi" far too often.
BUSINESS_TEXT = re.compile(r"økonomi|regnskap|budsjett|innkjøp|anskaffels|logistikk|supply chain|controlling|analyse|analytics|finans|finance|shipping|forretning|business|salg|sales|kommersiell|commercial|marked", FLAGS)

NEAR_HOME_COUNTIES = {"oslo", "akershus", "viken"}

MASTER = re.compile(r"mastergrad|master'?s degree|master degree|masternivå|\bmaster i\b|\bmaster in\b|siviløkonom|sivilingeniør|høyere grad|cand\.", FLAGS)
BACHELOR_OK = re.compile(r"bachelor|bachelorgrad|3-årig|treårig|nyutdannet|newly graduated|recent graduate|studenter|students?\b|ingen erfaring|uten erfaring|no experience", FLAGS)
SOFT = re.compile(r"ønskelig|fordel|gjerne|preferably|preferred|nice to have|a plus|an advantage|beneficial|er en fordel", FLAGS)
YEARS = re.compile(r"(?:minimum|minst|min\.|at least|over)?\s*(\d{1,2})\s*\+?\s*(?:[-–]\s*\d{1,2}\s*)?(?:års?|years?'?)\b[^.\n]{0,50}?(?:erfaring|experience|arbeidserfaring)", FLAGS)
LONG_EXP = re.compile(r"lang erfaring|solid erfaring|bred erfaring|betydelig erfaring|omfattende erfaring|flere års|several years|extensive experience|proven track record|significant experience|substantial experience", FLAGS)
CERT = re.compile(r"statsautorisert|autorisasjon som|fagbrev|svennebrev|sertifikat klasse|førerkort klasse [cdbe]", FLAGS)
UNPAID = re.compile(r"ulønnet|unpaid|uten lønn|ikke lønnet", FLAGS)

# Rough Norwegian 2026 entry-level pay. "amount" is in "unit".
# Order matters: the first pattern that matches the title wins.
# Anchors: KS guaranteed pay for roles without education requirement is about
# 418 600 kr (2026), SSB average pay for all employees 746 700 kr (2025);
# typical BI bachelor graduate starting pay is in the low-to-mid 500 000s.
ROLE_PAY = [
    (re.compile(r"sommer.*(intern|praksis|student)|summer intern|internship|praktikant|\bintern\b", FLAGS), "month", 40000, "sommerinternship / internship"),
    (SERVICE, "hour", 215, "deltids servicejobb"),
    (re.compile(r"student|deltid|part[- ]time|helg|ekstrahjelp|sommerjobb|sommervikar", FLAGS), "hour", 235, "studentjobb"),
    (re.compile(r"shipbrok|chartering|befrakt|skipsmegl", FLAGS), "year", 620000, "junior shipbroking/chartering"),
    (re.compile(r"trainee|graduate|nyutdannet", FLAGS), "year", 570000, "trainee/graduate"),
    (re.compile(r"controller|analyst|analytiker|finans|finance|investment|treasury", FLAGS), "year", 580000, "junior analytiker/controller"),
    (re.compile(r"innkjøp|procurement|purchas|buyer|sourcing|anskaffels", FLAGS), "year", 550000, "innkjøper"),
    (re.compile(r"supply chain|forsyning|planlegger|planner", FLAGS), "year", 560000, "supply chain / planlegger"),
    (re.compile(r"shipping|maritim|rederi|operations", FLAGS), "year", 570000, "shipping/operations"),
    (re.compile(r"logisti|transport|spedi|freight|disponent|toll|customs|ordre|order", FLAGS), "year", 520000, "logistikkoordinator"),
    (re.compile(r"regnskap|accountant|accounting|økonomimedarbeider|økonomiassistent|lønnsmedarbeider|payroll|faktur|invoic", FLAGS), "year", 500000, "regnskap/økonomimedarbeider"),
    (re.compile(r"rådgiver|advisor|konsulent|consultant|økonom", FLAGS), "year", 560000, "konsulent/rådgiver"),
    (re.compile(r"kundeservice|customer|salg|sales|account", FLAGS), "year", 470000, "salg/kundeservice"),
    (re.compile(r"koordinator|coordinator", FLAGS), "year", 520000, "koordinator"),
]
DEFAULT_PAY = ("year", 510000, "kontorstilling, nyutdannet")
HOURS_PER_YEAR = 1950  # 37.5 h x 52 weeks


def annualize(unit, amount):
    return int(round(amount * (12 if unit == "month" else HOURS_PER_YEAR if unit == "hour" else 1)))


# Places within roughly 75 km (straight line) of Nesodden. Municipalities as
# NAV/Jobbnorge write them, plus common town names used in adverts.
NEAR_MUNICIPALITIES = {
    # Oslo and Akershus
    "oslo", "nesodden", "frogn", "nordre follo", "ås", "vestby", "enebakk", "lillestrøm", "lørenskog", "rælingen",
    "bærum", "asker", "nittedal", "gjerdrum", "ullensaker", "nannestad", "eidsvoll", "hurdal", "nes", "aurskog-høland",
    # Østfold
    "moss", "råde", "våler", "fredrikstad", "sarpsborg", "indre østfold", "rakkestad", "marker", "skiptvet",
    # Buskerud
    "drammen", "lier", "øvre eiker", "modum", "ringerike", "hole", "kongsberg", "flesberg", "sigdal", "krødsherad",
    # Vestfold and Innlandet
    "holmestrand", "horten", "tønsberg", "færder", "lunner", "jevnaker", "gran",
}
NEAR_TOWNS = {
    "nesoddtangen", "fagerstrand", "bjørnemyr", "drøbak", "ski", "kolbotn", "langhus", "oppegård", "sofiemyr", "vinterbro",
    "lysaker", "fornebu", "sandvika", "stabekk", "høvik", "bekkestua", "billingstad", "slependen", "hvalstad", "vollen",
    "heggedal", "gjettum", "skøyen", "kjeller", "strømmen", "skjetten", "fjellhamar", "jessheim", "gardermoen", "kløfta",
    "råholt", "årnes", "bjørkelangen", "hønefoss", "hokksund", "mjøndalen", "vikersund", "askim", "mysen", "spydeberg",
    "rygge", "sande", "svelvik", "sætre", "hurum", "røyken", "slemmestad", "nærsnes", "tofte", "son", "hølen", "kongsberg",
    "lillestrøm", "lørenskog", "nittedal", "hagan", "kirkenær", "sørumsand", "fetsund", "blystadlia", "eidsvoll verk",
}
