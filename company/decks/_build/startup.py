from lib import *
prs=new_deck(); T=24; n=[0]
def S(bg=PAPER,dark=False,src=None,chrome_on=True):
    n[0]+=1; s=blank(prs,bg)
    if chrome_on: chrome(s,n[0],T,dark,src)
    return s

# 1 COVER ---------------------------------------------------------------
n[0]+=1; s=blank(prs,DEEP)
constellation(s,[(7.6,0.9),(8.7,1.6),(9.9,1.05),(11.1,1.9),(10.2,3.0),(11.6,3.9),(12.5,2.7),(9.2,4.3),(8.0,3.4)],edges=[(0,1),(1,2),(2,3),(3,4),(4,5),(3,6),(4,7),(7,8),(8,1)],r=0.08)
logo(s,0.7,1.35,6.3,True)
text(s,0.75,3.3,6.6,1.6,'Before you take a second opinion, know exactly what to ask.',28,True,WHITE,ls=1.0)
pill(s,0.75,5.3,2.6,0.4,'INVESTOR DECK  ·  PRE-SEED',AMBER,INK,10)
text(s,3.5,5.33,5,0.4,'November 2026',12,color=MUTE_D,anchor='m')
text(s,0.75,6.55,11,0.5,'Prototype stage  ·  Fictional data only  ·  Rohini AI is not a doctor and does not diagnose, prescribe or give treatment advice.',10,color=MUTE_D)
notes(s,"Open with the tagline, not the company. 'Rohini' is a star in Indian astronomy (Aldebaran) - a guiding star. The logo's amber dots are the nodes of a star map: records that become connected. Say: we help the patient, so the doctor can help the patient.")

# 2 PRESS RELEASE ------------------------------------------------------
s=S(INK,True)
title(s,'Working backwards  ·  the one-paragraph pitch','Imagine the launch headline we want to earn.',True,w=9)
card(s,0.6,2.0,7.4,2.9,INK2,'2C4A45',shadow=False)
text(s,0.95,2.3,6.8,3.1,[[('“Rohini AI turns a plastic folder of scattered records into one calm page.” ',{'size':21,'bold':True,'color':WHITE})],
 [('Patients arrive at the clinic prepared. Doctors read one page, not a pile of photos. Nothing is diagnosed, nothing is prescribed, and every claim is checked against the person’s own documents.',{'size':13.5,'color':MUTE_D})]],spacing=12,ls=1.05)
for i,(h,b,c) in enumerate([('PATIENT GETS','A plain-language summary + the questions worth asking',MINT),('DOCTOR GETS','A one-page brief: timeline, medicines as written, gaps, disagreements',AMBER),('NOBODY GETS','A diagnosis from a machine. Ever.',RED)]):
    y=2.0+i*1.25
    rect(s,8.4,y,4.3,1.1,INK2,'2C4A45',0.75,rad=0.14); rect(s,8.4,y,0.09,1.1,c)
    text(s,8.7,y+0.14,3.9,0.3,h,10,True,c); text(s,8.7,y+0.42,3.9,0.65,b,12.5,color=WHITE)
text(s,0.6,5.3,8,0.6,'Amazon-style test: if we cannot write this headline honestly, the product is not ready.',11,italic=True,color=MUTE_D)
notes(s,"Bezos method: write the press release first. The three boxes are the whole product promise. The red box is the brand: we never cross into diagnosis. That boundary is also our regulatory safety (CDSCO device line, NMC rules).")

# 3 HOOK ---------------------------------------------------------------
s=S(PAPER,False,'Sources: Indian J Community Med (Apr 2024); North India OPD-flow study; two medicine-OPD studies')
title(s,'The minutes problem','Across Indian hospitals, patients wait for hours and are heard for minutes.',False,w=8.6,size=27)
mx=6.4/242.8
for k,(lab,wt,ct) in enumerate([('Government teaching hospital, North India',242.8,12.8),('Tertiary hospital, Kolkata (2024)',98.6,6.5)]):
    y=2.45+k*1.55
    text(s,0.6,y,7,0.3,lab,12,True,MUTE)
    rect(s,0.6,y+0.35,wt*mx,0.45,TEAL,rad=0.08); text(s,0.75,y+0.35,5,0.45,f'WAIT  {wt:g} min',13,True,WHITE,anchor='m')
    rect(s,0.6,y+0.9,max(ct*mx,0.12),0.45,AMBER,rad=0.06); text(s,0.6+ct*mx+0.12,y+0.9,5,0.45,f'DOCTOR  {ct:g} min',13,True,INK,anchor='m')
card(s,0.6,5.65,7.1,1.2,SOFTAMB,'E8C98C',shadow=False)
text(s,0.85,5.7,6.7,1.1,[[('Two more OPD studies: ',{'bold':True}),('a medicine OPD averaged 6.2 minutes per consult, another 7.0. ',{}),('There is no national survey of consult time in India. ',{'bold':True,'color':RED}),('That gap is the opportunity: nobody measures the first minutes.',{})]],12,anchor='m',ls=1.05)
labels=[('Handwritten parchi',-7,AMBER),('Lab report (photo)',4,MINT),('WhatsApp PDF',-3,'FFFFFF'),('Discharge slip',6,'FFFFFF'),('Old scan report',-5,SOFT)]
for i,(lb,r,c) in enumerate(labels):
    x,y=8.85+(i%2)*0.35,1.75+i*0.9
    rect(s,x,y,3.9,1.0,c,LINE,1,rad=0.06,rot=r)
    text(s,x+0.25,y+0.25,3.4,0.5,lb,13,True,INK).rotation=r
stamp(s,10.3,0.45,2.5,'PARCHI','= the prescription slip',AMBER,5)
notes(s,"We deliberately use two different hospitals, not one: Kolkata 2024 (wait 98.6 min, consult 6.5) and a North India government teaching hospital (wait 242.8 min, consult 12.8). Two medicine-OPD studies show 6.2 and 7.0 minutes. Be honest: there is NO nationally representative survey of consultation time in India. Say that is why we will measure it ourselves with a stopwatch test. 'Parchi' = prescription slip.")

# 4 PARCHI -------------------------------------------------------------
s=S(PAPER,False,'Sources: OPD studies 2024-26; NMC via Parliament 2025; BCG survey via The Week, Apr 2026; ABDM/PIB 2026; Rohini research (observed, unmeasured)')
title(s,'Problem mnemonic  ·  P.A.R.C.H.I','Six reasons good care gets lost between the folder and the doctor.',False,w=10.5,size=26)
cards=[('P','Paper everywhere','Prescriptions, scans and lab sheets live as paper and phone photos. Patients carry folders between clinics.'),
('A','Appointments are short','Hospital studies: waits of 1.6 to 4 hours, consults of 6 to 13 minutes. India has 1 doctor per 1,263 people.'),
('R','Records don’t talk','93.95 crore ABHA IDs and 104 crore linked records exist, yet cross-facility retrieval is still thin.'),
('C','Chatbots guess','85% of Indian consumers already use AI for health; 61% prefer an instant answer to waiting (BCG, 2026). Generic AI has not seen your records.'),
('H','Handwriting & formats','Handwritten, regional-language and photo records are the hardest input. Rohini’s focus (observed, accuracy not yet measured).'),
('I','Inconsistent results','Dates, doses and medicine lists differ across reports. Patients cannot spot it; a tired doctor may miss it.')]
for i,(L,h,b) in enumerate(cards):
    x=0.6+(i%3)*4.1; y=2.15+(i//3)*2.35
    card(s,x,y,3.85,2.15)
    rect(s,x+0.25,y+0.25,0.8,0.8,INK,rad=0.16); text(s,x+0.25,y+0.25,0.8,0.8,L,30,True,GOLD,align='c',anchor='m')
    text(s,x+1.2,y+0.3,2.5,0.7,h,15,True,INK,anchor='m')
    text(s,x+0.25,y+1.2,3.4,0.9,b,10.5,color=MUTE,ls=1.0)
notes(s,"Mnemonic: PARCHI. Each letter is a real, observable failure. R, C and A are backed by 2024-2026 data; P, H and I are observed patterns from Indian clinics and our own product research - we have NOT measured them yet and say so. Note the Hindi word is used once, as a memory hook.")

# 5 COST ---------------------------------------------------------------
s=S(INK,True,'Sources: NSO/MoSPI health survey, NSS 80th round, Jan-Dec 2025 (released Apr 2026); NHA 2021-22 (Sep 2024); IRDAI-reported FY24 data via Moneylife')
title(s,'What the gap costs, nationally','Indian families pay for confusion in cash.',True,w=9,size=29)
big_stat(s,0.6,1.95,3.9,'₹34,064','out-of-pocket per hospital stay','Private ₹50,508 vs public ₹6,631 (NSS 2025, excl. childbirth)',MINT,True,34)
big_stat(s,4.6,1.95,3.9,'₹3.56 lakh Cr','household out-of-pocket spend, a year','39.4% of all health spending, 2021-22 (NHA, provisional)',GOLD,True,34)
big_stat(s,8.6,1.95,4.1,'₹26,038 Cr','insurance claims rejected, FY24','about 11% of claims; many fail on paperwork and waiting periods',MINT,True,34)
text(s,0.6,4.15,6,0.3,'OUT-OF-POCKET SHARE OF ALL HEALTH SPEND (%)',10,True,GOLD)
ch=bar_chart(s,0.5,4.4,6.2,2.45,['2013-14','2017-18','2021-22'],[('OOPE %',[64.2,48.8,39.4])],[MINT],dark=True,fmt='0.0"%"',gap=80)
color_points(ch,['2C6F68','2C9F94',MINT])
card(s,7.2,4.3,5.5,2.5,INK2,'2C4A45',shadow=False)
text(s,7.45,4.45,5.0,2.3,[[('In plain words',{'bold':True,'color':GOLD,'size':14})],[('The share paid from pockets is falling, but a private hospital stay still costs 7.6 times a public one. Every missed record, repeat test or unasked question lands on a family. We will not claim a savings number until we measure it.',{'size':12,'color':WHITE})]],spacing=6,ls=1.05)
notes(s,"All national numbers. NSS 80th round (Jan-Dec 2025, released April 2026): average out-of-pocket per hospitalisation (excluding childbirth) Rs 34,064; private (incl. government-empanelled private) Rs 50,508; public Rs 6,631; medians Rs 24,000 vs Rs 1,100. NHA 2021-22: out-of-pocket Rs 3,56,254 crore, 39.4% of total health spend (provisional). Claims rejected FY24: about Rs 26,038 crore, about 11% (another dataset says 16%).")

# 6 INDIA BY THE NUMBERS ----------------------------------------------
s=S(PAPER,False,'Sources: NMC via Parliament 2025; Health Dynamics of India 2022-23; PIB Sep 2026; Union Budget 2026-27; Parliament Aug 2025; ABDM Jul 2026; IAMAI-Kantar; MoHFW Oct 2026')
title(s,'India by the numbers','The patients, the doctors and the digital pipes: all national figures.',False,w=11.5,size=27)
tiles=[('13.86 lakh','registered allopathic doctors','1 doctor per 1,263 people (WHO: 1,000)',TEAL),
('79.9%','specialist shortfall in rural CHCs','4,413 available vs 21,964 needed',RED),
('48.5 crore','Ayushman Bharat cards','13.25 crore admissions, ₹2.03 lakh Cr paid',TEAL),
('₹1,06,530 Cr','Union health budget 2026-27','about 10% more than last year',TEAL),
('5 cr + 3 cr','adults diagnosed with high BP and diabetes','in government screening, 2025',AMBER),
('93.95 crore','ABHA digital health IDs','104 crore health records linked',TEAL),
('958 million','internet users, 57% in rural India','98% of users go online in Indian languages',AMBER),
('50 crore','eSanjeevani teleconsultations','crossed in Sep 2026',TEAL)]
for i,(num,lab,sub,c) in enumerate(tiles):
    x=0.6+(i%4)*3.08; y=2.0+(i//4)*2.3
    card(s,x,y,2.95,2.1); rect(s,x,y,2.95,0.09,c)
    text(s,x+0.2,y+0.25,2.6,0.6,num,24,True,c); text(s,x+0.2,y+0.95,2.6,0.5,lab,12.5,True,INK,ls=1.0); text(s,x+0.2,y+1.5,2.6,0.55,sub,10.5,color=MUTE,ls=1.0)
text(s,0.6,6.6,12,0.4,'So what: India has the patients, the doctors’ scarcity and the digital pipes. What is missing is understanding.',12.5,True,TEAL)
notes(s,"Everything on this slide is national. Doctors: 13.86 lakh allopathic (NMC, Parliament 2025), 1:1,263 (1:811 including AYUSH). Rural CHC specialists: 4,413 of 21,964 needed in March 2023, a 79.9% shortfall (Health Dynamics of India 2022-23). PM-JAY: 48.5 crore cards, 13.25 crore admissions worth Rs 2.03 lakh crore as of Aug-Sep 2026. Budget 2026-27: Rs 1,06,530.42 crore. NCD screening: over 5 crore hypertension and 3 crore diabetes diagnosed (Parliament, Aug 2025). ABDM: 93.95 crore ABHA IDs, 104 crore records linked (Jul 2026). IAMAI-Kantar: 958M users in 2025; 98% of 2024 users used Indic languages. eSanjeevani crossed 50 crore consults in Sep 2026.")

# 6 WHY NOW ------------------------------------------------------------
s=S(PAPER,False,'Sources: PIB/NHA/ABDM 2025-26; IAMAI-Kantar Internet in India 2025; OpenAI Jan 2026; DPDP Rules Nov 2025; MoHFW eSanjeevani Oct 2026')
title(s,'Why now','Four clocks started ticking at the same time.',False,w=9)
text(s,0.6,2.0,5.6,0.3,'HEALTH RECORDS LINKED TO ABHA (CRORE)',10,True,AMBER)
ch=bar_chart(s,0.5,2.2,5.9,3.4,['Feb 2025','Jul 2025','May 2026','Jul 2026'],[('Records',[49.06,61,100,104])],[TEAL],fmt='0',gap=55)
color_points(ch,['8CC9C3','5FB3AB',TEAL,INK])
text(s,0.6,5.75,5.8,0.9,'Digital records are exploding, but a record linked is not a record understood. Rohini sits on top of this plumbing, not against it.',11.5,color=MUTE,ls=1.0)
items=[('1','AI-first health behaviour','230M people ask ChatGPT health questions weekly; ChatGPT Health (Jan 2026) links records in the US only.',MINT),
('2','India is online, in its own languages','958M internet users in 2025, 57% rural; 98% of users use Indic languages (IAMAI-Kantar).',AMBER),
('3','Remote care is normal','50 crore eSanjeevani teleconsultations crossed in Sep 2026.',MINT),
('4','Trust is becoming law','DPDP Rules notified 13 Nov 2025; core duties apply from 13 May 2027. Privacy by design is a moat.',AMBER)]
for i,(k,h,b,c) in enumerate(items):
    y=2.0+i*1.18
    card(s,6.9,y,5.85,1.05)
    oval(s,7.1,y+0.27,0.5,fill=c); text(s,7.1,y+0.27,0.5,0.5,k,16,True,INK,align='c',anchor='m')
    text(s,7.8,y+0.1,4.8,0.3,h,13,True,INK); text(s,7.8,y+0.4,4.8,0.65,b,10.5,color=MUTE,ls=1.0)
notes(s,"Uber's deck won on 'why now' (GPS in every phone). Ours: records are digital, behaviour is AI-first, remote care is normal, and DPDP makes trust a requirement. ABDM: 93.95 crore ABHA IDs, 104 crore records linked (Jul 2026). The competitive risk (OpenAI and Anthropic launched consumer record features in Jan 2026) is on the competition slide - say it before the investor does.")

# 8 AI WAVE ------------------------------------------------------------
s=S(DEEP,True,'Sources: Elsevier Clinician of the Future 2025/2026; BCG via The Week Apr 2026; OpenAI Jan 2026; PIB Feb 2026; Inc42; Digital Health News; Venture Intelligence')
title(s,'The AI wave and the money','Doctors and patients already use AI. Capital is picky but still moving.',True,w=11,size=27)
text(s,0.6,2.0,6,0.3,'INDIAN CLINICIANS WHO USE AI FOR WORK (%)',10,True,GOLD)
ch=bar_chart(s,0.5,2.2,5.4,3.4,['2024','2025','2026'],[('Clinicians using AI',[12,41,42])],[MINT],dark=True,fmt='0"%"',gap=70)
color_points(ch,['2C6F68','2C9F94',MINT])
text(s,0.6,5.7,5.4,1.0,'Only about 16% use AI for clinical decisions: most use is admin and research. Doctors are ready for tools that save time, not tools that decide.',11.5,color=MUTE_D,ls=1.05)
rows=[('85%','of Indian consumers use AI tools for personal health (BCG, 2026)'),('230M','people ask ChatGPT health questions every week, worldwide (OpenAI, Jan 2026)'),('Feb 2026','Government launched SAHI and BODH to guide and validate health AI; CDSCO issued draft AI-software rules (Oct 2025)'),('$1.1B','raised by Indian AI startups in Jan-Sep 2026; Q3 alone up 265% year on year (Inc42)'),('$447–700M','Indian healthtech funding in 2025, down from about $707M in 2024; H1 2026 about $310M. Fewer, bigger bets.')]
for i,(a_,b_) in enumerate(rows):
    y=2.0+i*0.95; rect(s,6.4,y,6.35,0.85,INK2,'2C4A45',0.75,rad=0.1)
    text(s,6.55,y,1.9,0.85,a_,17,True,GOLD,anchor='m'); text(s,8.5,y,4.1,0.85,b_,10.5,color=WHITE,anchor='m',ls=1.0)
notes(s,"Elsevier Clinician of the Future: 12% of Indian clinicians used AI in 2024, 41% in 2025 (292 Indian respondents), 42% in the 2026 edition (other write-ups say 48%; sources differ). Only 16% used it for clinical decision support in 2025. Funding: Inc42 counts about $700M across 54 healthtech deals in 2025; Venture Intelligence counts $447M versus $707M in 2024 (methods differ); Digital Health News reports about $310M for H1 2026. Capital favours tools that fit clinical workflow and show proof.")

# 7 ROHINI ------------------------------------------------------------
s=S(DEEP,True)
title(s,'Solution mnemonic  ·  R.O.H.I.N.I','From pile of papers to prepared patient, in six moves.',True,w=10,size=28)
steps=[('R','Read','Photos, PDFs, handwritten slips, in English and Hindi',MINT),('O','Order','One timeline of your history, with gaps marked',AMBER),
('H','Highlight','Missing information and records that disagree',MINT),('I','Inquire','Personalised questions to ask your doctor',AMBER),
('N','Navigate','Share a one-page brief by link or clinic QR',MINT),('I','Improve','Doctor taps confirm / correct: the Confirmed Case File (built, switched off)',AMBER)]
xs=[1.0,3.05,5.1,7.15,9.2,11.25]; ys=[3.4,4.35,3.4,4.35,3.4,4.35]
constellation(s,[(x+0.5,y+0.5) for x,y in zip(xs,ys)],lw=1.5,alpha=60,r=0.0001,glow=False)
for (L,h,b,c),x,y in zip(steps,xs,ys):
    oval(s,x-0.05,y-0.05,1.1,fill=c,alpha=18); oval(s,x,y,1.0,fill=INK2,line=c,lw=2.5)
    text(s,x,y,1.0,1.0,L,36,True,c,align='c',anchor='m')
    up=(y<4)
    ty=y-1.55 if up else y+1.2
    text(s,x-0.6,ty,2.2,0.35,h,15,True,WHITE,align='c'); text(s,x-0.6,ty+0.35,2.2,1.0,b,10,color=MUTE_D,align='c',ls=1.0)
text(s,0.6,6.65,12,0.4,'Preparation, not diagnosis.  R-O-H-I-N-I is also how a clinic can remember what we do in one breath.',11.5,italic=True,color=MUTE_D)
notes(s,"The mnemonic maps to the real pipeline (extraction, timeline, gap and conflict logic, question generation, share link, doctor confirmation). The sixth step, Confirmed Case File, is built but behind a flag until validation and consent gates close - say it plainly.")

# 8 PRODUCT ------------------------------------------------------------
s=S(PAPER,False,'Illustration with a fictional demo case. Product is a prototype running on synthetic data only.')
title(s,'What it looks like','Two screens, one conversation: the patient’s and the doctor’s.',False,w=11,size=27)
mock_phone(s,0.9,1.95,3.7,4.85,True)
text(s,1.15,2.3,3.2,0.3,'YOUR SUMMARY',9,True,MUTE_D)
rect(s,1.15,2.6,3.2,1.25,INK2,rad=0.14); text(s,1.3,2.7,2.95,1.1,'Your angiography report describes about 80% narrowing in one heart artery.',11.5,color=WHITE,ls=1.0)
rect(s,1.15,4.0,3.2,1.1,'1F3B36','5A7F79',1,rad=0.14); text(s,1.3,4.08,2.95,1.0,[[('MISSING INFORMATION',{'size':8,'bold':True,'color':MINT})],[('No heart ultrasound in your reports. You may want to ask if one has been done.',{'size':10.5,'color':WHITE})]],spacing=3,ls=1.0)
rect(s,1.15,5.25,3.2,1.3,TEAL,rad=0.14); text(s,1.3,5.33,2.95,1.2,[[('A QUESTION TO ASK',{'size':8,'bold':True,'color':'CFF3EF'})],[('Could an ultrasound change the decision or the timing?',{'size':11.5,'bold':True,'color':WHITE})]],spacing=3,ls=1.0)
# doctor paper
rect(s,5.4,1.95,3.9,4.85,WHITE,LINE,1,rad=0.06,rot=-2)
text(s,5.7,2.2,3.4,0.3,'DOCTOR’S ONE-PAGE BRIEF',9,True,AMBER).rotation=-2
rows=[('Timeline','ECG, admission, angiography'),('Medicines as written','5 listed, 1 dose differs between papers'),('Results vs printed range','HbA1c, lipids shown next to range'),('Missing','No echocardiogram in file'),('Records disagree','Admission date differs by 1 day')]
for i,(a,b) in enumerate(rows):
    y=2.65+i*0.8; rect(s,5.7,y,3.35,0.7,SOFT,rad=0.08,rot=-2)
    text(s,5.85,y+0.08,3.1,0.25,a,9.5,True,TEAL).rotation=-2; text(s,5.85,y+0.34,3.1,0.3,b,9.5,color=INK).rotation=-2
# callouts
for i,(h,b) in enumerate([('No source chips, no clutter','Claims are checked behind the scenes; the page stays short.'),('Doctor view stays factual','“Records disagree”, not “possible diseases”. Safer side of the device line.'),('Hindi + English','Reports in both languages today.')]):
    y=2.0+i*1.6; card(s,9.8,y,3.0,1.45); text(s,10.0,y+0.15,2.65,0.35,h,12,True,INK); text(s,10.0,y+0.55,2.65,0.9,b,10,color=MUTE,ls=1.0)
notes(s,"Everything here is a fictional demo case from our own prototype copy. Demo moment: show the patient screen, then the doctor page. Do NOT show real records. The founder decision of 24 Nov: no source links in the patient or doctor view because they add reading time.")

# 9 TRUST --------------------------------------------------------------
s=S(INK,True,'Source: Rohini AI product rules (README, safety lint, claims audit). Release gates still open.')
title(s,'Trust by design','The safest startup in health is the one with the clearest “no”.',True,w=10,size=28)
card(s,0.6,2.2,5.9,3.9,INK2,'8A3A46',shadow=False)
text(s,0.9,2.4,5.4,0.4,'ROHINI NEVER…',12,True,RED)
bullets(s,0.9,2.95,5.3,['diagnoses a condition','prescribes or changes a medicine','tells anyone to stop a medicine','says a doctor is right or wrong','decides whether a procedure should happen'],13,WHITE,dot=RED)
card(s,6.8,2.2,5.95,3.9,INK2,'2C7A72',shadow=False)
text(s,7.1,2.4,5.4,0.4,'ROHINI ALWAYS…',12,True,MINT)
bullets(s,7.1,2.95,5.4,['says plainly it is AI, not a doctor','checks claims against the person’s own documents and removes unsupported ones','keeps the data owner in control (delete my data)','charges flat fees: no commission, no referral fee, no ads for rank','stays on fictional data until three release gates close'],12.5,WHITE,dot=MINT)
stamp(s,10.5,0.5,2.2,'BHAROSA','= trust',GOLD,5)
notes(s,"Wysa-style clinical safety case is our next document. Gate status (honest): no AI provider zero-data-retention evidence yet; legal counsel brief ready but not sent; Play health declaration pending. Until those close, no real patient data touches the system. 'Bharosa' is the Hindi word for trust - a single stamp, used once.")

# 10 MARKET ------------------------------------------------------------
s=S(PAPER,False,'Doctors: NMC 2025. Internet users: IAMAI 2025. Seat price is a placeholder.')
title(s,'Market size','Start with one clinic seat. Size it bottom-up.',False,w=9,size=28)
oval(s,0.7,1.9,4.9,fill=SOFT,line=TEAL,lw=1); oval(s,1.5,2.9,3.3,fill='BFE3DF',line=TEAL,lw=1); oval(s,2.15,3.95,2.0,fill=TEAL)
text(s,0.7,2.15,4.9,0.4,'TAM  ₹3,325 Cr / yr',14,True,INK,align='c'); text(s,1.5,3.25,3.3,0.4,'SAM  ₹332 Cr',13,True,INK,align='c'); text(s,2.15,4.5,2.0,0.5,'SOM  ₹2.4 Cr',13,True,WHITE,align='c')
rows=[('TAM (upper bound)','13.86 lakh registered allopathic doctors × ₹23,988 a year (₹1,999 × 12).'),
('SAM (scenario)','10% of doctors: solo, small-clinic and nursing-home practices reachable by a clinic QR ≈ 1.39 lakh seats.'),
('SOM (3-year goal)','1,000 clinic seats ≈ ₹2.4 Cr gross a year. A deliberately small, provable start.'),
('Patient side (extra)','If just 1 in 1,000 of 958M internet users (≈ 9.6 lakh) buys one ₹99 report a year ≈ ₹9.5 Cr.')]
for i,(a,b) in enumerate(rows):
    y=1.9+i*1.15; card(s,6.1,y,6.65,1.02); text(s,6.3,y+0.12,2.1,0.8,a,12,True,TEAL,anchor='m'); text(s,8.4,y+0.1,4.2,0.85,b,10.5,color=INK,anchor='m',ls=1.0)
text(s,6.1,6.55,6.6,0.3,'Illustrative arithmetic, not a forecast. No reliable clinic count exists.',9.5,italic=True,color=MUTE)
notes(s,"Ashneer-style: do not pretend. We did not find a trustworthy number of small clinics (sources range from 35,000 nursing homes/clinics to ~70,000 hospitals depending on definition). So we size from the doctor count. The point: even a 0.07% share of the doctor universe is a business; the patient side is upside, not the plan.")

# 11 THREE DOORS ------------------------------------------------------
s=S(DEEP,True,'Pricing: Rohini credits doc (patient plans); clinic range from recommendation memo. Detail in the Business Model deck.')
title(s,'Business model  ·  three doors, one product','P-C-N: Patient pays per report. Clinic pays a seat. Network pays a plan.',True,w=11.5,size=26)
doors=[('P','PATIENT DOOR','Pay per report, no subscription','Free first report · ₹99 Single · ₹499 Family (3) · ₹1,399 Care (10)',MINT),
('C','CLINIC DOOR','Flat monthly seat','₹999–1,999 / month test range, 30-day trial; cases beyond fair use paid by patient credit',AMBER),
('N','NETWORK DOOR','Annual flat plan','Nursing homes, international-patient desks; labs later. Never per referral.',MINT)]
for i,(L,h,sub,b,c) in enumerate(doors):
    x=0.6+i*4.15
    rect(s,x,2.15,3.9,3.9,INK2,c,1.5,rad=0.2)
    oval(s,x+0.3,2.4,0.9,fill=c); text(s,x+0.3,2.4,0.9,0.9,L,32,True,INK,align='c',anchor='m')
    text(s,x+0.3,3.5,3.4,0.3,h,12,True,c); text(s,x+0.3,3.85,3.4,0.8,sub,17,True,WHITE,ls=1.0); text(s,x+0.3,4.8,3.4,1.2,b,11,color=MUTE_D,ls=1.05)
text(s,0.6,6.3,12,0.4,'Rules: flat fees only. No lead selling, no paid ranking, no data marketplace. (NMC referral and advertising rules; counsel to confirm.)',11,italic=True,color=GOLD)
notes(s,"Mnemonic P-C-N. The patient door is the funnel and the proof; the clinic door is the recurring revenue; the network door is later. Clinic price is a PLACEHOLDER the founder has not confirmed; test range 999-1,999 by asking doctors, not guessing.")

# 12 UNIT ECONOMICS ----------------------------------------------------
s=S(PAPER,False,'Source: Rohini finance model (company/finance.md, 23 Nov 2026). ESTIMATES: model prices from aggregators, not verified from provider pages.')
title(s,'Unit economics','A ₹99 report costs us ₹3 to ₹16 in AI. The risk is model choice, not scale.',False,w=11.8,size=26)
text(s,0.6,2.0,6,0.3,'ONE ₹99 SINGLE REPORT (₹)',10,True,AMBER)
ch=bar_chart(s,0.5,2.2,6.6,3.7,['Best case','Base','Worst case'],[('Net received after GST, store fee, refunds',[73.2,67.4,50.0]),('AI cost, full 51-specialist run (Luna)',[3.0,6.2,16.2])],[TEAL,AMBER],legend=True,fmt='0.0',gap=60,overlap=-10)
card(s,7.5,2.0,5.25,1.45); text(s,7.7,2.1,2.4,0.9,'₹61',34,True,TEAL); text(s,9.4,2.18,3.2,1.1,[[('margin per Single report (base)',{'bold':True,'size':12})],[('₹70 best, ₹33 worst, before fixed costs',{'size':10,'color':MUTE})]],spacing=3)
card(s,7.5,3.6,5.25,1.45); text(s,7.7,3.7,2.4,0.9,'62–76',34,True,AMBER); text(s,9.4,3.78,3.2,1.1,[[('paid reports a month to break even',{'bold':True,'size':12})],[('on base fixed costs of about ₹4,850 / month',{'size':10,'color':MUTE})]],spacing=3)
card(s,7.5,5.2,5.25,1.45,SOFTAMB,'E8C98C'); text(s,7.7,5.3,4.9,1.3,[[('Red flag we publish ourselves',{'bold':True,'size':12,'color':RED})],[('On Gemini Flash-Lite in the worst case, margin on a Single drops to about ₹2. With a frontier model on all 51 specialists the plan loses money. Routing cuts cost 60–75%.',{'size':10.5})]],spacing=4,ls=1.0)
notes(s,"This is where investors usually probe. Namita/Kunal-style questions: execution discipline, unit economics. Show we already know where it breaks. Free first report is a cost: at 5-20% conversion, free-report cost per paying customer can exceed the AI cost of the paid report. We have not measured conversion.")

# 13 COMPETITION -------------------------------------------------------
s=S(PAPER,False,'Positioning is our assessment from public information (YourStory Nov 2025; OpenAI Jan 2026); absence of a feature in search is not proof it does not exist.')
title(s,'Competition','Everyone helps someone. Nobody bridges patient to doctor on messy Indian records.',False,w=11.5,size=25)
gx,gy,gw,gh=0.9,2.1,6.2,4.5
rect(s,gx,gy,gw,gh,WHITE,LINE,1,rad=0.06); line(s,gx+gw/2,gy,gx+gw/2,gy+gh,LINE,1); line(s,gx,gy+gh/2,gx+gw,gy+gh/2,LINE,1)
text(s,gx,gy+gh+0.05,gw,0.3,'Generic / US-first   ←   built for Indian records   →   India-first',9,color=MUTE,align='c')
text(s,0.1,gy+0.1,0.75,0.5,'DOCTOR-side',8.5,True,MUTE); text(s,0.1,gy+gh-0.55,0.75,0.5,'PATIENT-side',8.5,True,MUTE)
def dot(x,y,l,c,tc=INK,d=0.34):
    oval(s,gx+x*gw-d/2,gy+y*gh-d/2,d,fill=c); text(s,gx+x*gw+0.25,gy+y*gh-0.2,2.2,0.5,l,10,True,tc,anchor='m')
dot(0.18,0.3,'Ambient scribes',MUTE_D); dot(0.62,0.2,'Eka Care (EMR + PHR)',TEAL); dot(0.7,0.42,'Practo',MUTE_D)
dot(0.15,0.75,'ChatGPT Health',MUTE_D); dot(0.58,0.7,'Rohini AI',AMBER,INK,0.5)
text(s,7.5,2.05,5.2,0.3,'WHO TO WATCH',10,True,AMBER)
rows=[('Eka Care','≈65,000 doctors, ≈18M users, ≈$3M revenue, ≈$19.8M raised. The real overlap; could ship patient prep in months. Weak spot: neutrality (sells EMR to doctors).'),
('ChatGPT Health / Claude','Launched Jan 2026. Record linking is US-first. Strong brand, no Indian clinic network.'),
('Practo, scribes','Booking and doctor-side documentation. Crowded and funded; we do not compete here.')]
for i,(a,b) in enumerate(rows):
    y=2.4+i*1.35; card(s,7.5,y,5.25,1.2); text(s,7.7,y+0.1,4.9,0.3,a,12,True,TEAL); text(s,7.7,y+0.4,4.9,0.8,b,10,color=INK,ls=1.0)
text(s,7.5,6.5,5.2,0.5,'Our edge is not “we read records”. It is trust, neutrality, Indian-record accuracy and a doctor network.',10.5,True,RED)
notes(s,"Say the threat before they do: OpenAI and Anthropic shipped consumer record features in Jan 2026; Eka Care has distribution with ~65k doctors. Our answer is the next slide. Keep positioning language careful: 'we found none' is a shallow-search statement, not proof of absence.")

# 14 MOAT --------------------------------------------------------------
s=S(INK,True,'Status from company/strategy/borrow-and-differentiate.md. Candidates need founder approval; none is proven yet.')
title(s,'Defensibility','A moat we build layer by layer, with the status of each shown.',True,w=10.5,size=27)
layers=[('Neutrality','No commission, no referral, no lead sales. Works across clinics and labs because the patient holds it.','POLICY',MINT,10.5),
('On-device redaction','Strip names and IDs on the phone before upload. Makes the privacy story true; nobody in India shows it.','DESIGN SPIKE',GOLD,9.0),
('Accuracy Ledger','Publish measured Indian-record accuracy with method and failure modes. First edition est. Mar–Apr 2027.','SPEC DONE',MINT,7.5),
('Confirmed Case File','Treating doctor taps confirm / correct. The patient carries a clinician-confirmed record. Needs consent and a real network.','BUILT, SWITCHED OFF',AMBER,6.0)]
for i,(h,b,st,c,w_) in enumerate(layers):
    y=2.15+i*1.12; bw=9.0
    rect(s,0.6,y,bw,1.0,INK2,c,1.5,rad=0.12)
    text(s,0.95,y+0.1,3.8,0.35,h,14,True,c)
    text(s,0.95,y+0.47,bw-0.7,0.5,b,10,color=WHITE,ls=1.0)
    pill(s,0.6+bw-1.95,y+0.12,1.8,0.3,st,c,INK,8)
text(s,0.6,6.65,9,0.4,'Bottom layer is easiest to copy; top layer is hardest. We stack them.',10.5,italic=True,color=MUTE_D)
card(s,9.9,2.15,2.85,4.3,INK2,'2C4A45',shadow=False)
text(s,10.1,2.3,2.5,4.1,[[('Honest rating',{'bold':True,'size':13,'color':GOLD})],[('Two real moats: Confirmed Case File and Accuracy Ledger.',{'size':11,'color':WHITE})],[('One promising new idea: on-device redaction.',{'size':11,'color':WHITE})],[('Big AI firms and Eka could copy features. They cannot copy trust earned clinic by clinic.',{'size':11,'color':MINT,'bold':True})]],spacing=10,ls=1.05)
notes(s,"Musk first-principles view: what cannot be copied by a bigger company in a quarter? Data and trust that accumulate. The Confirmed Case File makes every doctor tap improve our accuracy and trust. The risk is that doctors will not take the one tap - test it in week one with fictional cases.")

# 15 GTM ---------------------------------------------------------------
s=S(PAPER,False,'Source: company/strategy/recommendation.md (24 Nov 2026) and 90-day plan. All pre-launch; no real patient data until gates close.')
title(s,'Go-to-market','Win one city, one clinic at a time. Indore first.',False,w=9,size=28)
steps=[('1','Time-and-motion test','10–20 doctors read a raw pile of fictional records, then our brief. Stopwatch, not claims.'),
('2','Doctor interviews','10–20 founder-led interviews: records time, willingness to pay, red lines.'),
('3','5 design-partner clinics','Solo / small specialist clinics first. Test version on fictional cases.'),
('4','Clinic QR → patients','A QR at the clinic desk sends patients’ briefs to the clinic inbox.'),
('5','Consented pilots','Real data only after the three gates and doctor validation close.')]
constellation(s,[(1.5+i*2.5,3.3) for i in range(5)],lw=2,alpha=70,r=0.0001,glow=False)
for i,(k,h,b) in enumerate(steps):
    x=0.6+i*2.5
    oval(s,x+0.45,2.8,1.0,fill=AMBER if i%2==0 else TEAL); text(s,x+0.45,2.8,1.0,1.0,k,30,True,WHITE if i%2 else INK,align='c',anchor='m')
    text(s,x,4.05,1.95,0.6,h,13,True,INK,align='c'); text(s,x-0.05,4.7,2.05,1.5,b,10,color=MUTE,align='c',ls=1.0)
card(s,0.6,6.0,12.15,0.8,SOFTAMB,'E8C98C',shadow=False)
text(s,0.85,6.0,11.7,0.8,[[('Channels we use: ',{'bold':True}),('clinic QR and share link · Hindi + English content · word of mouth between patients and doctors.   ',{}),('Channels we avoid: ',{'bold':True,'color':RED}),('paid doctor ranking, lead selling, influencer endorsements.',{})]],11,anchor='m')
notes(s,"The 'Shark Tank' lens: distribution beats features. A clinic QR sits at the exact moment of need. CAC for patients through clinics is near zero marginal; we do not have measured CAC yet. Decide the first segment: solo/small specialist (our pick) vs international-desk hospitals (~507,000 medical-purpose foreign arrivals in 2025, MoT).")

# 16 WHERE WE ARE ------------------------------------------------------
s=S(DEEP,True,'Source: repository PROGRESS.md and docs (Nov 2026). Counts are lines/tests, not users.')
title(s,'Where we really are','Built a lot. Proven nothing yet. We show both columns.',True,w=10,size=28)
card(s,0.6,2.1,6.0,4.4,INK2,'2C7A72',shadow=False); text(s,0.9,2.25,5.4,0.35,'BUILT',12,True,MINT)
for i,(a,b) in enumerate([('~28.8k','lines of backend code'),('~3.3k','backend tests'),('488','frontend tests'),('405','database security (pgTAP) assertions')]):
    x=0.9+(i%2)*2.8; y=2.75+(i//2)*1.0; text(s,x,y,1.6,0.6,a,26,True,GOLD); text(s,x+1.45,y+0.12,1.3,0.7,b,9.5,color=MUTE_D,ls=1.0)
text(s,0.9,4.85,5.4,1.6,['Next.js app + FastAPI backend, Supabase with row-level security','51-specialist registry, 15-stage orchestration, safety lint','Report builder, question tracker, credits and plans','20 synthetic evaluation cases; Android release in preparation'],10.5,color=WHITE,spacing=3,ls=1.0)
card(s,6.9,2.1,5.85,4.4,INK2,'8A3A46',shadow=False); text(s,7.2,2.25,5.4,0.35,'NOT YET',12,True,RED)
bullets(s,7.2,2.8,5.3,['Real users: 0','Real patient data: none (gates closed)','Accuracy: not measured','Doctor validation: not done','Revenue: ₹0'],13,WHITE,dot=RED,gap=9)
text(s,7.2,5.8,5.3,0.6,'We would rather show an honest empty column than invent a number.',11,italic=True,color=GOLD)
notes(s,"Ashneer-style straight talk. No fake traction. This slide is the opposite of vanity metrics: everything on the left is verifiable in the repo; everything on the right is what the raise funds. 'Doctor validation' is the founder's new top priority.")

# 17 RISKS -------------------------------------------------------------
s=S(PAPER,False,'Source: company/strategy/recommendation.md; DPDP Rules timeline (Nov 2025); NMC/CDSCO points need counsel confirmation.')
title(s,'Risks, said first','Seven ways this could fail, and what we do about each.',False,w=9,size=28)
risks=[('Big AI copies the feature','Compete on trust, Indian-record accuracy, doctor network. Review quarterly.'),
('Doctors will not use another screen','One-tap confirm; test in week one.'),
('Time saved is small','Measure with a stopwatch before pricing on it.'),
('Regulation (CDSCO, NMC, DPDP)','Stay on the “preparation” side; counsel review; DPDP duties from May 2027.'),
('Model price or quality shifts','Gateway with tiered models; routed plan cuts cost 60–75%.'),
('Free-report cost > margin','Measure conversion; cap free usage; routed plan for briefs.'),
('No real data yet','Gates, doctor validation and consented pilots come first.')]
for i,(a,b) in enumerate(risks):
    col=i%2; row=i//2; x=0.6+col*6.15; y=2.0+row*1.15
    card(s,x,y,5.95,1.0); rect(s,x,y,0.09,1.0,AMBER if i%2==0 else TEAL)
    text(s,x+0.3,y+0.1,5.5,0.3,a,12.5,True,INK); text(s,x+0.3,y+0.45,5.5,0.5,b,10.5,color=MUTE,ls=1.0)
notes(s,"Name the risks yourself - sophisticated investors trust founders who do. The strongest are #1 (copycat) and #7 (no real-world proof). The raise is explicitly sized to retire #2, #3 and #7.")

# 18 TEAM --------------------------------------------------------------
s=S(INK,True,'Founder details from the founder’s résumé (12 Sep 2026). Agent roster: company/roster.md. Agents draft; the founder approves.')
title(s,'Team','A founder who turns messy data into trusted decisions, plus seven AI specialists.',True,w=11.5,size=26)
card(s,0.6,2.0,6.6,4.75,INK2,'2C7A72',shadow=False)
oval(s,0.9,2.25,1.0,fill=GOLD); text(s,0.9,2.25,1.0,1.0,'AG',26,True,INK,align='c',anchor='m')
text(s,2.1,2.3,5.0,0.4,'Akshat Gupta',22,True,WHITE); text(s,2.1,2.78,5.0,0.4,'Founder & CEO, Rohini AI  ·  Indore',12,color=MINT)
bullets(s,0.95,3.5,6.0,['B.Tech, AI & Data Science (2022–2026), Chameli Devi Group of Institutions, Indore','Built data pipelines: cut data-prep time 60% (PinnacleAI); cut pipeline delay from about 280 ms to under 100 ms (AIMS360)','Adobe Analytics Global Challenge: user-journey analysis, +14% engagement','Led a 6-member engineering team at Smart India Hackathon 2023'],11.5,WHITE,dot=GOLD,gap=5)
text(s,0.95,6.1,6.0,0.55,'Why this fit: Rohini is a messy-data problem. Reading, checking and ordering scattered records is the founder’s craft.',11,True,MINT,ls=1.0)
cx,cy=10.0,3.25
roster=['Chief of staff','Clinic partnerships','Growth & content','Compliance & trust','Clinical quality','Engineering','Finance & analytics']
import math
pts=[]
for i,r in enumerate(roster):
    a_=-math.pi/2+i*2*math.pi/7; pts.append((cx+2.25*math.cos(a_),cy+1.15*math.sin(a_)))
for (px,py) in pts: line(s,cx,cy,px,py,MINT,1.2)
for (px,py),r in zip(pts,roster):
    oval(s,px-0.1,py-0.1,0.2,fill=AMBER); text(s,px-0.95,py+(-0.42 if py<cy else 0.14),1.9,0.3,r,10,True,WHITE,align='c')
oval(s,cx-0.6,cy-0.6,1.2,fill=INK2,line=GOLD,lw=2.5); text(s,cx-0.6,cy-0.6,1.2,1.2,'FOUNDER',10,True,GOLD,align='c',anchor='m')
card(s,7.6,4.75,5.15,2.0,INK2,'2C4A45',shadow=False)
text(s,7.8,4.85,4.8,1.9,[[('Operating rule',{'bold':True,'size':13,'color':MINT})],[('Agents never contact anyone, publish, merge, deploy, pay or touch real patient data without the founder’s yes.',{'size':11.5,'color':WHITE})],[('First hires: a registered-doctor advisor and counsel.',{'size':11.5,'color':GOLD})]],spacing=5,ls=1.03)
notes(s,"Founder facts come from the founder's own resume (PinnacleAI 2024-25, AIMS360 2023-24, Adobe Analytics Global Challenge 2024, Smart India Hackathon 2023, B.Tech AI and Data Science 2022-2026). They are self-reported; be ready to explain each. The 'why this fit' line is our framing, add your personal reason for choosing healthcare in your own words.")

# 19 ASK ---------------------------------------------------------------
s=S(PAPER,False,'PROPOSAL for the founder to confirm. Allocation is a planning draft, not a commitment.')
title(s,'The ask','Proposed: ₹2 Cr pre-seed for 18 months to turn a prototype into proof.',False,w=11.8,size=27)
cd=CategoryChartData(); cats=['Product & clinical validation 35%','Compliance, legal & security 15%','Go-to-market (Indore clinics) 20%','AI & infrastructure 10%','Team & operations 10%','Reserve 10%']; vals=[35,15,20,10,10,10]
cd.categories=cats; cd.add_series('Use of funds',vals)
gf=s.shapes.add_chart(XL_CHART_TYPE.DOUGHNUT,Inches(0.5),Inches(1.9),Inches(5.6),Inches(4.6),cd); ch=gf.chart; style_chart(ch,False,True,10)
cols=[TEAL,INK,AMBER,MINT,GOLD,'AAB9B6']
for i,c in enumerate(cols):
    pt=ch.plots[0].series[0].points[i]; pt.format.fill.solid(); pt.format.fill.fore_color.rgb=C(c)
ch.plots[0].has_data_labels=True; dl=ch.plots[0].data_labels; dl.number_format='0"%"'; dl.number_format_is_linked=False; dl.font.size=Pt(11); dl.font.bold=True; dl.font.color.rgb=C(WHITE)
text(s,2.55,3.85,1.5,0.7,'₹2 Cr',24,True,INK,align='c')
text(s,6.5,2.0,6,0.3,'WHAT THE MONEY UNLOCKS (MILESTONES)',10,True,AMBER)
ms=[('Months 0–3','Release gates closed; counsel engaged; doctor validation protocol running'),('Months 3–9','5 design-partner clinics live; time-and-motion evidence; Accuracy Ledger method'),('Months 9–14','First consented pilots; clinic price validated; 1,000 paid reports'),('Months 14–18','Accuracy Ledger edition 1; ~50 paying clinics; seed-ready proof')]
for i,(a,b) in enumerate(ms):
    y=2.4+i*1.0; card(s,6.5,y,6.25,0.88); pill(s,6.65,y+0.24,1.35,0.4,a,AMBER if i%2==0 else TEAL,INK if i%2==0 else WHITE,9.5); text(s,8.15,y+0.08,4.5,0.75,b,11,color=INK,anchor='m',ls=1.0)
text(s,6.5,6.5,6.2,0.5,'Terms (instrument, valuation) are for the founder and investor to set. 50 clinics × ₹1,999 = ₹99,950 / month before GST and costs.',9.5,italic=True,color=MUTE)
notes(s,"The size is a proposal sized to the plan: low fixed costs (₹3,090-12,722/month for infrastructure) mean most money buys validation, legal safety and time. The founder must confirm the number and terms. Never present this as fixed.")

# 20 CLOSE -------------------------------------------------------------
n[0]+=1; s=blank(prs,DEEP)
constellation(s,[(1.0,1.0),(2.4,1.7),(3.6,1.1),(5.0,1.9),(6.2,1.2),(7.5,2.0),(8.7,1.3),(10.0,2.1),(11.4,1.4),(12.5,2.0)],r=0.07,lw=1.2)
logo(s,3.4,2.4,6.5,True)
text(s,1.5,4.3,10.3,1.2,'We are not building a doctor. We are building the best-prepared patient and the best-informed first two minutes of every consultation.',20,True,WHITE,align='c',ls=1.05)
text(s,1.0,5.75,11.3,1.0,[[('Akshat Gupta  ·  Founder & CEO',{'bold':True,'size':14,'color':WHITE})],[('ai.rohinicorp@gmail.com   ·   +91 62666 13244',{'size':12,'color':GOLD})],[('linkedin.com/company/therohiniai   ·   linkedin.com/in/akshat2803',{'size':12,'color':GOLD})]],align='c',spacing=3)
text(s,0.5,7.0,12.3,0.3,f'{n[0]:02d} / {T:02d}',9,color=MUTE_D,align='r')
notes(s,"Close on the guiding-star idea: Rohini is the star that guides. Ask for the next step: a 30-minute call with 3 clinic design partners, and a pre-seed conversation.")

# 22 GLOSSARY -----------------------------------------------------------
s=S(PAPER)
title(s,'Plain-English glossary','Every hard word in this deck, in one line.',False,w=9,size=28)
terms=[('TAM / SAM / SOM','Biggest possible market / the part we can reach / the part we aim to win first.'),
('Pre-seed','The first small investment, before the product has real customers.'),
('Unit economics','Does one sale make or lose money? Price minus the cost of serving it.'),
('CAC','Customer acquisition cost: what it costs to win one customer.'),
('ABHA / ABDM','India’s digital health ID and the national system that links health records.'),
('DPDP Act','India’s privacy law: you must ask clearly before using someone’s data.'),
('CDSCO','The regulator for medical devices and some medical software.'),
('NMC','National Medical Commission: the doctors’ regulator.'),
('NSS / NSO','The government’s national household surveys and the office that runs them.'),
('EMR / PHR','Doctor’s digital record of a patient / the patient’s own health record.'),
('Routed plan','Ask only the few relevant AI specialists, not all 51. Cheaper.'),
('Confirmed Case File','Records the patient’s own doctor has tapped “confirm” on.')]
for i,(a_,b_) in enumerate(terms):
    x=0.6+(i%3)*4.1; y=1.95+(i//3)*1.2
    card(s,x,y,3.9,1.05); text(s,x+0.2,y+0.1,3.5,0.3,a_,12.5,True,TEAL); text(s,x+0.2,y+0.42,3.5,0.65,b_,10.5,color=INK,ls=1.0)

# 23 SOURCES ----------------------------------------------------------
s=S(PAPER)
title(s,'Appendix','Sources and how to read the numbers.',False,w=9,size=28)
src=[('Waiting vs consult time','Kolkata hospital (Indian J Community Med, Apr 2024); North India govt hospital OPD study; two medicine-OPD studies.'),
('Hospital cost','NSO/MoSPI Health survey, NSS 80th round (Jan-Dec 2025, released Apr 2026): ₹34,064 average per stay; private ₹50,508, public ₹6,631.'),
('Health spend','National Health Accounts 2020-22 (MoHFW, 25 Sep 2024): ₹3,56,254 Cr out-of-pocket, 39.4%; provisional.'),
('Doctors, specialists','NMC data in Parliament replies 2025: 13.86 lakh doctors; 1:1,263. Health Dynamics of India 2022-23: 4,413 of 21,964 CHC specialists.'),
('Insurance, budget','PIB Sep 2026: 48.5 crore Ayushman cards, 13.25 crore admissions. Union Budget 2026-27: ₹1,06,530 Cr health ministry.'),
('Claims','IRDAI-reported FY24 via Moneylife: ₹26,037.65 Cr (≈11%); a second dataset shows 16%.'),
('Disease, screening','Govt NCD screening (Parliament, Aug 2025): over 5 crore hypertension, 3 crore diabetes diagnosed. Counts, not total prevalence.'),
('Digital India','ABDM/PIB Jul 2026: 93.95 crore ABHA, 104 crore records. IAMAI-Kantar: 958M users, 57% rural, 98% Indic. eSanjeevani 50 crore (Oct 2026).'),
('AI behaviour','Elsevier Clinician of the Future 2025/26 (41-42% Indian clinicians use AI); BCG via The Week Apr 2026; OpenAI Jan 2026 (230M weekly).'),
('Rules','DPDP Rules 13 Nov 2025 (core duties 13 May 2027); SAHI and BODH Feb 2026; CDSCO draft AI-software rules Oct 2025. Counsel to confirm.'),
('Money, competitors','Inc42, Venture Intelligence, Digital Health News (funding; methods differ); YourStory Nov 2025 (Eka Care).'),
('Rohini figures','Repo docs: finance.md, credits.md, recommendation.md, PROGRESS.md. Cost figures are ESTIMATES; scenarios are illustrative.')]
for i,(a_,b_) in enumerate(src):
    col=i%2; row=i//2; x=0.6+col*6.15; y=1.9+row*0.85
    text(s,x,y,5.9,0.3,a_,11.5,True,TEAL); text(s,x,y+0.28,5.9,0.6,b_,9.5,color=INK,ls=1.0)
prs.save('../startup/Rohini-AI_Startup-Pitch-Deck.pptx'); print('saved',n[0])
