"""One-off helper used for rework v2 A3: append unprobed candidate sources to data/sources.yaml (enabled: false).
Safe to re-run: ids already in the file are skipped. Enabling a source is a separate, evidence-based step (A4)."""
from pathlib import Path
from urllib.parse import urlparse

import yaml

ROOT = Path(__file__).resolve().parent.parent
# id, short, name, list_url, state, dept, level
C = [
    # SSC regional offices
    ("ssc-sr", "SSC SR", "Staff Selection Commission Southern Region", "https://sscsr.gov.in/", None, "ssc", "central"),
    ("ssc-kkr", "SSC KKR", "Staff Selection Commission Karnataka Kerala Region", "https://ssckkr.kar.nic.in/", None, "ssc", "central"),
    ("ssc-er", "SSC ER", "Staff Selection Commission Eastern Region", "https://sscer.org/", None, "ssc", "central"),
    ("ssc-wr", "SSC WR", "Staff Selection Commission Western Region", "https://sscwr.net/", None, "ssc", "central"),
    ("ssc-nwr", "SSC NWR", "Staff Selection Commission North Western Region", "https://sscnwr.org/", None, "ssc", "central"),
    ("ssc-mpr", "SSC MPR", "Staff Selection Commission Madhya Pradesh Region", "https://sscmpr.org/", None, "ssc", "central"),
    # Railway recruitment boards and cells
    ("rrb-ahmedabad", "RRB Ahmedabad", "Railway Recruitment Board Ahmedabad", "https://rrbahmedabad.gov.in/", None, "railway", "railway"),
    ("rrb-ajmer", "RRB Ajmer", "Railway Recruitment Board Ajmer", "https://rrbajmer.gov.in/", None, "railway", "railway"),
    ("rrb-bhopal", "RRB Bhopal", "Railway Recruitment Board Bhopal", "https://rrbbhopal.gov.in/", None, "railway", "railway"),
    ("rrb-bilaspur", "RRB Bilaspur", "Railway Recruitment Board Bilaspur", "https://rrbbilaspur.gov.in/", None, "railway", "railway"),
    ("rrb-chennai", "RRB Chennai", "Railway Recruitment Board Chennai", "https://rrbchennai.gov.in/", None, "railway", "railway"),
    ("rrb-gorakhpur", "RRB Gorakhpur", "Railway Recruitment Board Gorakhpur", "https://rrbgkp.gov.in/", None, "railway", "railway"),
    ("rrb-guwahati", "RRB Guwahati", "Railway Recruitment Board Guwahati", "https://rrbguwahati.gov.in/", None, "railway", "railway"),
    ("rrb-kolkata", "RRB Kolkata", "Railway Recruitment Board Kolkata", "https://rrbkolkata.gov.in/", None, "railway", "railway"),
    ("rrb-mumbai", "RRB Mumbai", "Railway Recruitment Board Mumbai", "https://rrbmumbai.gov.in/", None, "railway", "railway"),
    ("rrb-muzaffarpur", "RRB Muzaffarpur", "Railway Recruitment Board Muzaffarpur", "https://rrbmuzaffarpur.gov.in/", None, "railway", "railway"),
    ("rrb-secunderabad", "RRB Secunderabad", "Railway Recruitment Board Secunderabad", "https://rrbsecunderabad.nic.in/", None, "railway", "railway"),
    ("rrb-trivandrum", "RRB Thiruvananthapuram", "Railway Recruitment Board Thiruvananthapuram", "https://rrbthiruvananthapuram.gov.in/", None, "railway", "railway"),
    ("rrb-jammu", "RRB Jammu", "Railway Recruitment Board Jammu Srinagar", "https://rrbjammu.nic.in/", None, "railway", "railway"),
    ("rrb-malda", "RRB Malda", "Railway Recruitment Board Malda", "https://rrbmalda.gov.in/", None, "railway", "railway"),
    ("rrc-nr", "RRC NR", "Railway Recruitment Cell Northern Railway", "https://rrcnr.org/", None, "railway", "railway"),
    ("rrc-cr", "RRC CR", "Railway Recruitment Cell Central Railway", "https://rrccr.com/", None, "railway", "railway"),
    ("rrc-wr", "RRC WR", "Railway Recruitment Cell Western Railway", "https://rrc-wr.com/", None, "railway", "railway"),
    ("rrc-ser", "RRC SER", "Railway Recruitment Cell South Eastern Railway", "https://rrcser.co.in/", None, "railway", "railway"),
    ("rrc-ecr", "RRC ECR", "Railway Recruitment Cell East Central Railway", "https://rrcecr.gov.in/", None, "railway", "railway"),
    ("rrc-pryj", "RRC NCR", "Railway Recruitment Cell North Central Railway", "https://rrcpryj.org/", None, "railway", "railway"),
    # Banks
    ("sbi-careers-legacy", "SBI", "State Bank of India", "https://sbi.co.in/web/careers/current-openings", None, "bank", "bank"),
    ("rbi-opportunities", "RBI", "Reserve Bank of India", "https://opportunities.rbi.org.in/Scripts/Vacancies.aspx", None, "bank", "bank"),
    ("nabard-careers", "NABARD", "National Bank for Agriculture and Rural Development", "https://www.nabard.org/careers-notices.aspx", None, "bank", "bank"),
    # National testing and boards
    ("nta-ugcnet", "NTA UGC NET", "National Testing Agency UGC NET", "https://ugcnet.nta.ac.in/", None, "university", "central"),
    ("nta-neet", "NTA NEET", "National Testing Agency NEET UG", "https://neet.nta.nic.in/", None, "university", "central"),
    ("nta-cuet", "NTA CUET", "National Testing Agency CUET", "https://cuet.nta.nic.in/", None, "university", "central"),
    ("nta-jeemain", "NTA JEE Main", "National Testing Agency JEE Main", "https://jeemain.nta.nic.in/", None, "university", "central"),
    ("nios", "NIOS", "National Institute of Open Schooling", "https://www.nios.ac.in/", None, "board", "central"),
    ("cisce", "CISCE", "Council for the Indian School Certificate Examinations", "https://cisce.org/", None, "board", "central"),
    ("ncs-portal", "NCS", "National Career Service", "https://www.ncs.gov.in/", None, "other", "central"),
    ("dopt-recruitment", "DoPT", "Department of Personnel and Training", "https://dopt.gov.in/", None, "other", "central"),
    # Uttar Pradesh
    ("upsssc", "UPSSSC", "Uttar Pradesh Subordinate Service Selection Commission", "https://upsssc.gov.in/", "Uttar Pradesh", "state-psc", "state"),
    ("uppbpb", "UPPBPB", "Uttar Pradesh Police Recruitment and Promotion Board", "https://uppbpb.gov.in/", "Uttar Pradesh", "police", "state"),
    ("upmsp", "UP Board", "Uttar Pradesh Madhyamik Shiksha Parishad", "https://upmsp.edu.in/", "Uttar Pradesh", "board", "state"),
    ("up-scholarship", "UP Scholarship", "Uttar Pradesh Scholarship and Fee Reimbursement", "https://scholarship.up.gov.in/", "Uttar Pradesh", "other", "state"),
    ("uphesc", "UPHESC", "Uttar Pradesh Higher Education Services Commission", "https://uphesc.org/", "Uttar Pradesh", "teaching", "state"),
    ("ccsu", "CCS University", "Chaudhary Charan Singh University", "https://www.ccsuniversity.ac.in/", "Uttar Pradesh", "university", "university"),
    ("allduniv", "Allahabad University", "University of Allahabad", "https://www.allduniv.ac.in/", "Uttar Pradesh", "university", "university"),
    ("bhu", "BHU", "Banaras Hindu University", "https://www.bhu.ac.in/", "Uttar Pradesh", "university", "university"),
    # Bihar
    ("csbc-bihar", "CSBC Bihar", "Central Selection Board of Constable Bihar", "https://csbc.bihar.gov.in/", "Bihar", "police", "state"),
    ("bseb", "BSEB", "Bihar School Examination Board", "https://biharboardonline.bihar.gov.in/", "Bihar", "board", "state"),
    ("bihar-police", "Bihar Police", "Bihar Police", "https://police.bihar.gov.in/", "Bihar", "police", "state"),
    ("btsc-bihar", "BTSC", "Bihar Technical Service Commission", "https://btsc.bihar.gov.in/", "Bihar", "state-psc", "state"),
    ("bihar-pms", "Bihar Scholarship", "Bihar Post Matric Scholarship Portal", "https://pmsonline.bih.nic.in/", "Bihar", "other", "state"),
    ("patna-univ", "Patna University", "Patna University", "https://patnauniversity.ac.in/", "Bihar", "university", "university"),
    ("lnmu", "LNMU", "Lalit Narayan Mithila University", "https://www.lnmu.ac.in/", "Bihar", "university", "university"),
    # Madhya Pradesh
    ("mpesb", "MPESB", "Madhya Pradesh Employees Selection Board", "https://esb.mp.gov.in/", "Madhya Pradesh", "state-psc", "state"),
    ("mp-police", "MP Police", "Madhya Pradesh Police", "https://mppolice.gov.in/", "Madhya Pradesh", "police", "state"),
    ("mpbse", "MPBSE", "Madhya Pradesh Board of Secondary Education", "https://mpbse.nic.in/", "Madhya Pradesh", "board", "state"),
    ("mp-scholarship", "MP Scholarship", "Madhya Pradesh Scholarship Portal", "https://scholarshipportal.mp.nic.in/", "Madhya Pradesh", "other", "state"),
    # Rajasthan
    ("rssb", "RSSB", "Rajasthan Staff Selection Board", "https://rssb.rajasthan.gov.in/", "Rajasthan", "state-psc", "state"),
    ("rajasthan-police", "Rajasthan Police", "Rajasthan Police", "https://police.rajasthan.gov.in/", "Rajasthan", "police", "state"),
    ("rbse", "RBSE", "Rajasthan Board of Secondary Education", "https://rajeduboard.rajasthan.gov.in/", "Rajasthan", "board", "state"),
    ("uniraj", "Uniraj", "University of Rajasthan", "https://uniraj.ac.in/", "Rajasthan", "university", "university"),
    # Jharkhand
    ("jssc-gov", "JSSC", "Jharkhand Staff Selection Commission", "https://www.jssc.gov.in/", "Jharkhand", "state-psc", "state"),
    ("jac", "JAC", "Jharkhand Academic Council", "https://jac.jharkhand.gov.in/", "Jharkhand", "board", "state"),
    ("jharkhand-police", "Jharkhand Police", "Jharkhand Police", "https://jhpolice.gov.in/", "Jharkhand", "police", "state"),
    # Haryana
    ("hpsc", "HPSC", "Haryana Public Service Commission", "https://hpsc.gov.in/", "Haryana", "state-psc", "state"),
    ("haryana-police", "Haryana Police", "Haryana Police", "https://haryanapolice.gov.in/", "Haryana", "police", "state"),
    ("bseh", "BSEH", "Board of School Education Haryana", "https://bseh.org.in/", "Haryana", "board", "state"),
    ("mdu", "MDU Rohtak", "Maharshi Dayanand University", "https://mdu.ac.in/", "Haryana", "university", "university"),
    # Uttarakhand
    ("ukpsc", "UKPSC", "Uttarakhand Public Service Commission", "https://ukpsc.gov.in/", "Uttarakhand", "state-psc", "state"),
    ("uk-police", "Uttarakhand Police", "Uttarakhand Police", "https://uttarakhandpolice.uk.gov.in/", "Uttarakhand", "police", "state"),
    ("ubse", "UBSE", "Uttarakhand Board of School Education", "https://ubse.uk.gov.in/", "Uttarakhand", "board", "state"),
    # Delhi
    ("dsssb", "DSSSB", "Delhi Subordinate Services Selection Board", "https://dsssb.delhi.gov.in/", "Delhi", "state-psc", "state"),
    ("delhi-police", "Delhi Police", "Delhi Police", "https://delhipolice.gov.in/", "Delhi", "police", "state"),
    ("du", "Delhi University", "University of Delhi", "https://www.du.ac.in/", "Delhi", "university", "university"),
    ("edudel", "Delhi Education", "Directorate of Education Delhi", "https://edudel.nic.in/", "Delhi", "teaching", "state"),
    # Punjab
    ("ppsc", "PPSC", "Punjab Public Service Commission", "https://ppsc.gov.in/", "Punjab", "state-psc", "state"),
    ("psssb", "PSSSB", "Punjab Subordinate Services Selection Board", "https://sssb.punjab.gov.in/", "Punjab", "state-psc", "state"),
    ("punjab-police", "Punjab Police", "Punjab Police", "https://punjabpolice.gov.in/", "Punjab", "police", "state"),
    ("pseb", "PSEB", "Punjab School Education Board", "https://www.pseb.ac.in/", "Punjab", "board", "state"),
    # Gujarat
    ("gsssb", "GSSSB", "Gujarat Subordinate Service Selection Board", "https://gsssb.gujarat.gov.in/", "Gujarat", "state-psc", "state"),
    ("ojas-gujarat", "OJAS", "Gujarat OJAS recruitment portal", "https://ojas.gujarat.gov.in/", "Gujarat", "state-psc", "state"),
    ("gseb", "GSEB", "Gujarat Secondary and Higher Secondary Education Board", "https://gseb.org/", "Gujarat", "board", "state"),
    # Maharashtra
    ("mpsc", "MPSC", "Maharashtra Public Service Commission", "https://mpsc.gov.in/", "Maharashtra", "state-psc", "state"),
    ("maha-police", "Maharashtra Police", "Maharashtra Police", "https://mahapolice.gov.in/", "Maharashtra", "police", "state"),
    ("mahahsc", "Maharashtra Board", "Maharashtra State Board of Secondary and Higher Secondary Education", "https://www.mahahsscboard.in/", "Maharashtra", "board", "state"),
    # Other state commissions
    ("opsc", "OPSC", "Odisha Public Service Commission", "https://opsc.gov.in/", "Odisha", "state-psc", "state"),
    ("ossc", "OSSC", "Odisha Staff Selection Commission", "https://ossc.gov.in/", "Odisha", "state-psc", "state"),
    ("kpsc", "KPSC", "Karnataka Public Service Commission", "https://kpsc.kar.nic.in/", "Karnataka", "state-psc", "state"),
    ("keralapsc", "Kerala PSC", "Kerala Public Service Commission", "https://www.keralapsc.gov.in/", "Kerala", "state-psc", "state"),
    ("wbpsc", "WBPSC", "West Bengal Public Service Commission", "https://wbpsc.gov.in/", "West Bengal", "state-psc", "state"),
    ("wbssc", "WBSSC", "West Bengal School Service Commission", "https://wbssc.gov.in/", "West Bengal", "teaching", "state"),
    ("tspsc", "TSPSC", "Telangana State Public Service Commission", "https://www.tspsc.gov.in/", "Telangana", "state-psc", "state"),
    ("appsc", "APPSC", "Andhra Pradesh Public Service Commission", "https://psc.ap.gov.in/", "Andhra Pradesh", "state-psc", "state"),
    ("hppsc", "HPPSC", "Himachal Pradesh Public Service Commission", "https://www.hppsc.hp.gov.in/", "Himachal Pradesh", "state-psc", "state"),
    ("hpsssb", "HPSSSB", "Himachal Pradesh Staff Selection Commission", "https://hpsssb.hp.gov.in/", "Himachal Pradesh", "state-psc", "state"),
    ("cg-vyapam", "CG Vyapam", "Chhattisgarh Professional Examination Board", "https://vyapam.cgstate.gov.in/", "Chhattisgarh", "state-psc", "state"),
    # Defence and paramilitary
    ("joinindiannavy", "Indian Navy", "Indian Navy recruitment", "https://www.joinindiannavy.gov.in/", None, "defence", "defence"),
    ("crpf", "CRPF", "Central Reserve Police Force", "https://crpf.gov.in/", None, "defence", "defence"),
    ("bsf-rectt", "BSF", "Border Security Force recruitment", "https://rectt.bsf.gov.in/", None, "defence", "defence"),
    ("cisf-rectt", "CISF", "Central Industrial Security Force recruitment", "https://www.cisfrectt.cisf.gov.in/", None, "defence", "defence"),
    ("itbp-rectt", "ITBP", "Indo-Tibetan Border Police recruitment", "https://recruitment.itbpolice.nic.in/", None, "defence", "defence"),
    ("ssb-rectt", "SSB", "Sashastra Seema Bal", "https://ssb.nic.in/", None, "defence", "defence"),
    ("assam-rifles", "Assam Rifles", "Assam Rifles recruitment", "https://assamrifles.gov.in/", None, "defence", "defence"),
    # Postal, Anganwadi, scholarships, schemes
    ("indiapost-gds", "India Post GDS", "India Post Gramin Dak Sevak", "https://indiapostgdsonline.gov.in/", None, "postal", "central"),
    ("dop-gov", "Dept of Posts", "Department of Posts", "https://dop.gov.in/", None, "postal", "central"),
    ("wcd-central", "WCD", "Ministry of Women and Child Development", "https://wcd.nic.in/", None, "other", "central"),
    ("wcd-bihar", "WCD Bihar", "Bihar Social Welfare Department (Anganwadi)", "https://wcd.bih.nic.in/", "Bihar", "other", "state"),
    ("wcd-up", "WCD UP", "Uttar Pradesh Women and Child Development (Anganwadi)", "https://wcd.up.nic.in/", "Uttar Pradesh", "other", "state"),
    ("nsp", "NSP", "National Scholarship Portal", "https://scholarships.gov.in/", None, "other", "central"),
    ("minority-affairs", "Minority Affairs", "Ministry of Minority Affairs", "https://minorityaffairs.gov.in/", None, "other", "central"),
    ("pmkisan", "PM-KISAN", "PM-KISAN", "https://pmkisan.gov.in/", None, "other", "central"),
    ("myscheme", "myScheme", "myScheme national scheme portal", "https://www.myscheme.gov.in/", None, "other", "central"),
    ("pmindia", "PMO", "Prime Minister's Office", "https://www.pmindia.gov.in/", None, "other", "central"),
    ("ignou", "IGNOU", "Indira Gandhi National Open University", "https://www.ignou.ac.in/", None, "university", "university"),
    ("jnu", "JNU", "Jawaharlal Nehru University", "https://jnu.ac.in/", None, "university", "university"),
    ("aktu", "AKTU", "Dr. A.P.J. Abdul Kalam Technical University", "https://aktu.ac.in/", "Uttar Pradesh", "university", "university"),
]

path = ROOT / "data" / "sources.yaml"
text = path.read_text(encoding="utf-8")
have = {s["id"] for s in yaml.safe_load(text)["sources"]}
out = []
for sid, short, name, url, state, dept, level in C:
    if sid in have:
        continue
    out.append(f"""  - id: {sid}
    enabled: false
    reason: not yet probed on the Actions runner
    tos: {{verdict: not read, note: "candidate; read the terms once the probe passes."}}
    link_pattern: '(?i)\\.pdf(\\?|$)'
    exclude_pattern: '(?i)tender|annual|rti|calendar|bulletin|compendium|newsletter|brochure'
    adapter: notice-table
    list_url: {url}
    org: {{name: "{name}", short: "{short}", official_site: "{urlparse(url).scheme}://{urlparse(url).hostname}"}}
    level: {level}
    dept: {dept}
""" + (f"    state: {state}\n" if state else ""))
if out:
    path.write_text(text.rstrip("\n") + "\n" + "".join(out), encoding="utf-8", newline="\n")
print(f"added {len(out)} candidates")
