from lib import *
import math
prs=new_deck(); T=18; n=[0]
def S(bg=PAPER,dark=False,src=None):
    n[0]+=1; s=blank(prs,bg); chrome(s,n[0],T,dark,src); return s
def arrow(s,x1,y1,x2,y2,color=MINT,lw=2):
    c=line(s,x1,y1,x2,y2,color,lw); ln=c.line._get_or_add_ln(); t=etree.SubElement(ln,qn('a:tailEnd')); t.set('type','triangle'); return c

# 1 COVER
n[0]+=1; s=blank(prs,DEEP)
constellation(s,[(7.9,1.0),(9.2,1.8),(10.5,1.2),(11.7,2.2),(10.6,3.3),(12.2,4.2),(9.3,4.4),(8.4,3.2)],edges=[(0,1),(1,2),(2,3),(3,4),(4,5),(4,6),(6,7),(7,1)],r=0.08)
logo(s,0.7,1.3,6.3,True)
text(s,0.75,3.2,6.8,1.6,'The Business Model',34,True,WHITE); text(s,0.75,3.95,6.8,1.2,'How a patient-side preparation product becomes a durable, honest, profitable company.',16,color=MUTE_D,ls=1.05)
pill(s,0.75,5.45,4.3,0.4,'BUSINESS MODEL DECK  ·  NOV 2026',AMBER,INK,10)
text(s,0.75,6.15,11.5,0.4,'Akshat Gupta, Founder & CEO  ·  ai.rohinicorp@gmail.com  ·  +91 62666 13244  ·  linkedin.com/company/therohiniai',11,color=GOLD)
text(s,0.75,6.6,11.5,0.5,'Figures are estimates from our finance model unless marked as sourced. No revenue, users or accuracy have been measured yet.',10,color=MUTE_D)
notes(s,"Audience: partners, advisors and investors who want the machinery, not the story. Everything priced here is traceable to company/finance.md, docs/credits.md and the 24 Nov recommendation memo.")

# 2 CANVAS
s=S(PAPER,False,'Built from the Rohini repo, finance model and strategy memos. Items marked * are not live yet.')
title(s,'The model on one page','Nine blocks. One promise: help your doctor help you.',False,w=10,size=28)
def blk(x,y,w,h,head,items,fill=WHITE,hc=TEAL,tc=INK,sz=9.5):
    card(s,x,y,w,h,fill,LINE,0.1,shadow=False); text(s,x+0.15,y+0.1,w-0.3,0.3,head.upper(),9,True,hc)
    text(s,x+0.15,y+0.4,w-0.3,h-0.45,['• '+i for i in items],sz,color=tc,ls=1.0,spacing=2)
top=1.85
blk(0.6,top,2.4,2.2,'Key partners',['Clinics & nursing homes','Registered-doctor reviewers','Play Billing / Razorpay','AI providers (zero-retention terms)*','Counsel & CA'])
blk(0.6,top+2.3,2.4,1.7,'Key resources',['Case engine + 51-specialist registry','Safety lint, audit, RLS','Eval harness & gold set'])
blk(3.1,top,2.4,2.2,'Key activities',['Read messy records','Check claims vs documents','Measure accuracy (Ledger)*','Doctor validation','Compliance gates'])
blk(3.1,top+2.3,2.4,1.7,'Cost structure',['AI per case ₹3–46','Infra ₹3k–13k / month','Legal, CA, doctor reviewers','Support & GTM'],fill=SOFTAMB,hc=AMBER)
blk(5.6,top,2.9,4.0,'Value propositions',['PATIENT: understand your case; know what to ask','DOCTOR: one page, not a pile; gaps and disagreements flagged','CLINIC: faster first minutes; measured proof of time saved*','ALL: never a diagnosis; neutral; delete-my-data'],fill=INK,hc=GOLD,tc=WHITE,sz=10)
blk(8.6,top,2.0,2.2,'Relationships',['Self-serve app','Onboarding for clinics','Doctor confirm loop*'])
blk(8.6,top+2.3,2.0,1.7,'Channels',['Clinic QR / link','Play Store','Hindi + English content'])
blk(10.7,top,2.05,4.0,'Segments',['Patients & families','Solo / small specialist clinics','Nursing homes, 10–50 beds','International-patient desks','Labs (later)'])
card(s,0.6,top+4.15,12.15,0.75,SOFT,TEAL,0.1,shadow=False)
text(s,0.8,top+4.15,11.8,0.75,[[('REVENUE  ',{'bold':True,'color':TEAL,'size':10}),('P: report packs ₹99 / ₹499 / ₹1,399   ·   C: clinic seat ₹999–1,999 per month*   ·   N: annual desk plans*   ·   never per-referral, never ads for rank, never data sales',{'size':11})]],anchor='m')
notes(s,"Walk left to right: partners, activities, value, relationships, segments. The cost block is deliberately yellow: the AI cost per case is the number that can break the model. Items with * are planned or placeholders, not live.")

# 3 SEGMENTS
s=S(INK,True,'Segment priority from company/strategy/recommendation.md (24 Nov 2026). Pain is plausible but time lost is unmeasured.')
title(s,'Who we serve, in the order we win them','Customers and the job each one hires us for.',True,w=10,size=27)
segs=[('1','Patients & families','“Help me understand my reports and know what to ask.”','Pays per report, from ₹99','NOW',MINT),
('2','Solo & small specialist clinics','“Give me the history in one page before the patient sits down.”','Seat ₹999–1,999 / month','FIRST B2B',AMBER),
('3','Nursing homes & international desks','“Let my desk triage outside cases without endless calls.”','Annual flat plan','SECOND',MINT),
('4','Diagnostic labs','“Help patients understand reports; keep them with us.”','Flat subscription, never per referral','LATER',MUTE_D)]
for i,(k,h,j,p,tag,c) in enumerate(segs):
    x=0.6+i*3.1; rect(s,x,2.1,2.95,4.3,INK2,c,1.5,rad=0.18)
    oval(s,x+0.25,2.3,0.7,fill=c); text(s,x+0.25,2.3,0.7,0.7,k,24,True,INK,align='c',anchor='m')
    pill(s,x+1.55,2.45,1.2,0.3,tag,c,INK,8.5)
    text(s,x+0.25,3.2,2.5,0.8,h,15,True,WHITE,ls=1.0); text(s,x+0.25,4.05,2.5,1.2,j,11,italic=True,color=MUTE_D,ls=1.05)
    rect(s,x+0.25,5.4,2.45,0.02,c); text(s,x+0.25,5.55,2.5,0.7,p,11.5,True,c,ls=1.0)
notes(s,"Insurers/TPAs, employer benefits and pharma programmes are deliberately NOT here: long sales cycles, thin per-head revenue, and ethics/legal exposure. Say 'not now' out loud; it shows focus.")

# 3b DEMAND CHECK
s=S(PAPER,False,'Sources: PIB Sep 2026; Parliament Aug 2025; BCG via The Week Apr 2026; IAMAI-Kantar; NMC 2025; Elsevier 2025/26; Ministry of Tourism 2026; IMARC, Ken Research, MarkNtel, CARE Ratings')
title(s,'Demand check, all-India','Is there enough demand behind each door? National numbers say yes.',False,w=11.5,size=26)
cols=[('P','PATIENT DOOR',MINT,[('958M','internet users (57% rural); 98% use Indic languages'),('5 cr + 3 cr','adults diagnosed with high BP and diabetes in govt screening'),('85%','of consumers already use AI for health (BCG, 2026)')]),
('C','CLINIC DOOR',AMBER,[('13.86 lakh','registered allopathic doctors; 1 per 1,263 people'),('41–42%','of Indian clinicians use AI at work (Elsevier 2025/26)'),('79.9%','specialist shortfall in rural CHCs: scarcity of doctor time')]),
('N','NETWORK DOOR',TEAL,[('48.5 crore','Ayushman cards; 13.25 crore admissions in 38,000+ hospitals'),('5.07 lakh','foreigners who came for treatment in 2025'),('$11–19B','diagnostics market in 2025 (estimates vary by publisher); about 12% yearly growth (CARE)')])]
for i,(L,h,c,its) in enumerate(cols):
    x=0.6+i*4.15; card(s,x,2.0,3.95,4.7); rect(s,x,2.0,3.95,0.7,c,rad=0.12)
    text(s,x+0.25,2.0,3.5,0.7,f'{L}  ·  {h}',14,True,INK if c!=TEAL else WHITE,anchor='m')
    for k,(num,lab) in enumerate(its):
        y=2.9+k*1.25; text(s,x+0.25,y,3.5,0.5,num,24,True,TEAL if c!=TEAL else INK); text(s,x+0.25,y+0.5,3.5,0.7,lab,11,color=INK,ls=1.0)
notes(s,"Demand evidence per door. Patient: 958M users (IAMAI-Kantar 2025); govt NCD screening diagnosed over 5 crore hypertension and 3 crore diabetes (Parliament Aug 2025); 85% of Indian consumers use AI for health (BCG 2026). Clinic: 13.86 lakh doctors; Elsevier says 41% of Indian clinicians used AI in 2025, 42% in 2026; rural CHC specialists 4,413 of 21,964 needed. Network: 48.5 crore Ayushman cards, 13.25 crore admissions; 507,244 medical-purpose foreign arrivals in 2025; diagnostics estimates USD 11B (IMARC), 12.4B (Ken), 18.55B (MarkNtel), about 12% growth (CARE Ratings). These are demand signals, not our revenue.")

# 4 REVENUE STREAMS
s=S(PAPER,False,'Patient plans: docs/credits.md (GST included, one-time, rupees only). Clinic price is a placeholder pending founder decision.')
title(s,'Revenue model  ·  P-C-N','Three doors: Patient, Clinic, Network.',False,w=9,size=28)
cols=[('P','PATIENT DOOR',MINT,['Free: 1 report on signup','Single ₹99 · 1 report','Family ₹499 · 3 reports  (₹166 each, most popular)','Care ₹1,399 · 10 reports  (₹140 each)','One-time packs, no subscription'],'Role: funnel + proof'),
('C','CLINIC DOOR',AMBER,['Seat ₹999–1,999 / month (test range)','30-day free trial','Inbox, QR / share link, confirm tools','Fair-use briefs per seat; beyond that, patient credit pays','Flat fee only'],'Role: recurring revenue'),
('N','NETWORK DOOR',TEAL,['Annual plan for nursing homes and international desks','Labs: flat subscription, later','Never per referral or per lead','Priced by asking, not guessing'],'Role: scale later')]
for i,(L,h,c,its,role) in enumerate(cols):
    x=0.6+i*4.15; card(s,x,2.0,3.95,4.6); rect(s,x,2.0,3.95,0.9,c,rad=0.14)
    text(s,x+0.3,2.0,0.8,0.9,L,32,True,INK if c!=TEAL else WHITE,anchor='m'); text(s,x+1.1,2.0,2.7,0.9,h,13,True,INK if c!=TEAL else WHITE,anchor='m')
    bullets(s,x+0.3,3.15,3.4,its,10.5,INK,dot=c,gap=6)
    pill(s,x+0.3,6.05,2.4,0.34,role,SOFT,INK,9.5)
notes(s,"The patient door is deliberately cheap and one-time: low friction, builds the proof. The clinic door is where predictable revenue comes from. A seat-only price would lose money for busy clinics (next slides), so cases beyond fair use are paid from patient credits.")

# 5 PATIENT LADDER
s=S(PAPER,False,'Source: finance.md section 3. Net = after GST, Play fee (15% base) and refund allowance. AI cost: Luna, full plan, base case ₹6.2.')
title(s,'Patient pricing ladder','Every pack is profitable on the base case, even after the store takes its cut.',False,w=11.5,size=26)
text(s,0.6,2.05,6,0.3,'PER REPORT, ₹',10,True,AMBER)
ch=bar_chart(s,0.5,2.25,7.4,4.3,['Single ₹99','Family ₹499 (3)','Care ₹1,399 (10)'],[('List price per report',[99,166.3,139.9]),('Net received (Play, base)',[67.4,113.2,95.2]),('AI cost (base)',[6.2,6.2,6.2])],[MUTE_D,TEAL,AMBER],legend=True,fmt='0',gap=50,overlap=-5)
rows=[('Break-even AI cost','Single ₹50–73  ·  Family ₹84–123  ·  Care ₹71–103'),('Web (Razorpay) nets more','≈₹80 on a Single vs ≈₹67 via Play; web channel not in the app today'),('Blended (50/30/20 mix)','≈₹87 net per report, assumed mix')]
for i,(a,b) in enumerate(rows):
    y=2.2+i*1.15; card(s,8.2,y,4.55,1.0); text(s,8.4,y+0.1,4.2,0.3,a,12,True,TEAL); text(s,8.4,y+0.42,4.2,0.6,b,10.5,color=INK,ls=1.0)
card(s,8.2,5.7,4.55,0.95,SOFTAMB,'E8C98C',shadow=False); text(s,8.4,5.72,4.2,0.9,'Free first report costs ₹3–16 per signup (Luna). At 5–20% paid conversion that can exceed the AI cost of the paid report. Conversion is unmeasured.',10,color=INK,anchor='m',ls=1.0)
notes(s,"Play fee is unverified for India (sources conflict: 10/15/30%). We used 10/15/30 as best/base/worst. GST is taken as 18% inclusive - the accountant must confirm. Family is the 'most popular' anchor at ₹166 per report; Care is the volume pack for caregivers.")

# 6 CLINIC SEAT TRAP
s=S(INK,True,'Source: recommendation.md section 4 and finance.md. 300 briefs / month is an illustrative busy-clinic volume. Seat net of 18% GST = ₹1,694.')
title(s,'Clinic pricing: why a flat seat alone can lose money','300 briefs a month can cost more than the seat earns.',True,w=11.5,size=26)
text(s,0.6,2.05,7,0.3,'AI COST OF 300 BRIEFS PER MONTH (₹) VS SEAT REVENUE ₹1,694 (NET OF GST)',10,True,GOLD)
ch=bar_chart(s,0.5,2.3,7.6,4.3,['Gemini · full 51','Luna · full 51','Gemini · routed','Luna · routed'],[('AI cost, 300 briefs',[5160,1860,1950,690])],[AMBER],dark=True,fmt='#,##0',gap=60)
color_points(ch,[RED,AMBER,AMBER,MINT])
line(s,0.9,4.78,8.0,4.78,GOLD,1.5,dash=True)
text(s,5.0,4.4,3.2,0.3,'Seat net ≈ ₹1,694',10,True,GOLD)
card(s,8.5,2.1,4.25,4.4,INK2,'2C4A45',shadow=False)
text(s,8.75,2.25,3.8,4.2,[[('The fix: seat + credits',{'bold':True,'size':14,'color':GOLD})],
[('1. Seat covers the workspace, inbox and confirm tools.',{'size':11,'color':WHITE})],[('2. Each seat has a fair-use allowance of briefs.',{'size':11,'color':WHITE})],[('3. Beyond that, the patient’s own credit pays for the case.',{'size':11,'color':WHITE})],[('4. Briefs use the routed plan: 60–75% cheaper.',{'size':11,'color':WHITE})],[('Result: a busy clinic never turns our margin negative.',{'size':11.5,'bold':True,'color':MINT})]],spacing=8,ls=1.05)
notes(s,"This slide is the single most important pricing insight. Reminder cost is another small line: WhatsApp utility messages roughly ₹0.25-0.49 each, so ₹35-735 per clinic per month. Not a margin risk unless volumes explode.")

# 7 MARGIN MATRIX
s=S(PAPER,False,'Source: finance.md, unit margin per paid report (net received minus AI cost and failure load). ESTIMATES; model list prices unverified.')
title(s,'Unit margin per paid report','Margin holds on the model we use. It breaks on a frontier model.',False,w=11,size=27)
text(s,0.6,2.0,6,0.3,'MARGIN PER SINGLE REPORT, ₹ (LOW / BASE / HIGH COST)',10,True,AMBER)
ch=bar_chart(s,0.5,2.2,7.7,4.4,['Luna full','Luna routed','Gemini full','Gemini routed'],[('Low-cost case',[70.1,72.4,65.0,70.9]),('Base',[61.1,65.0,50.0,60.8]),('High-cost case',[33.1,43.0,2.2,30.3])],[MINT,TEAL,AMBER],legend=True,fmt='0',gap=50,overlap=-5)
card(s,8.5,2.1,4.25,2.0,'FBE9EA','E7B9BF',shadow=False)
text(s,8.7,2.2,3.9,1.8,[[('Not covered',{'bold':True,'size':13,'color':RED})],[('A hypothetical USD 1 / 4 model on all 51 specialists: −₹96 on a Single in the high case. At USD 5 / 20: loses ₹68–681 per report.',{'size':10.5})]],spacing=5,ls=1.0)
card(s,8.5,4.3,4.25,2.3,SOFT,'9CCFC8',shadow=False)
text(s,8.7,4.4,3.9,2.1,[[('Guardrails',{'bold':True,'size':13,'color':TEAL})],[('• Model tier via gateway, not hard-coded',{'size':10.5})],[('• Routed plan for briefs',{'size':10.5})],[('• Per-run budget cap (currently about ₹95, higher than net price: tighten)',{'size':10.5})],[('• Re-check prices quarterly',{'size':10.5})]],spacing=4,ls=1.0)
notes(s,"Honest message: output tokens drive cost, not input. We measured input offline (scripted); output is assumed. The first real calls with a live key will replace these ranges with measured numbers. That is milestone zero of the finance workstream.")

# 8 SCENARIOS
s=S(DEEP,True,'Source: finance.md section 5 (Base fee case, ₹1,999 clinic plan placeholder). Volumes are ASSUMPTIONS, not forecasts. Excludes doctor reviewers, legal, CA and marketing.')
title(s,'Monthly contribution, three scenarios','Break-even needs only 62–76 paid reports a month.',True,w=10.5,size=27)
text(s,0.6,2.0,7,0.3,'MONTHLY CONTRIBUTION AFTER AI, REMINDERS AND FIXED COSTS (₹)',10,True,GOLD)
ch=bar_chart(s,0.5,2.2,7.8,4.4,['A: 100 reports\n0 clinics','B: 500 reports\n10 clinics','C: 2,000 reports\n30 clinics'],[('Gemini full',[1554,41409,165947]),('Luna full',[3003,48656,194936])],[AMBER,MINT],dark=True,legend=True,fmt='#,##0',gap=55,overlap=-5)
for i,(a,b) in enumerate([('A','Patients only. Barely above zero: proves the floor is low.'),('B','10 clinics add ₹16k a month net; contribution ≈ ₹41–49k.'),('C','30 clinics + 2,000 reports ≈ ₹1.7–1.9 lakh a month.')]):
    y=2.1+i*1.45; card(s,8.6,y,4.15,1.3,INK2,'2C4A45',shadow=False); oval(s,8.8,y+0.35,0.6,fill=[AMBER,MINT,AMBER][i]); text(s,8.8,y+0.35,0.6,0.6,a,18,True,INK,align='c',anchor='m'); text(s,9.6,y+0.15,3.0,1.0,b,10.5,color=WHITE,anchor='m',ls=1.0)
text(s,8.6,6.5,4.2,0.4,'Real launch volume is zero until the trust gates close.',10,italic=True,color=GOLD)
notes(s,"Scenario C is not a prediction; it is what the arithmetic says if volumes of that size arrived. The business is not capital-hungry: fixed costs are ₹3k-13k per month. The raise buys time for validation and safety work, not servers.")

# 9 FLYWHEEL
s=S(PAPER,False,'Flywheel logic from recommendation.md (Confirmed Case File) and borrow-and-differentiate.md. Network effects are hypotheses to test.')
title(s,'The flywheel','Each doctor tap makes the next patient’s brief more trusted.',False,w=8.5,size=27)
cx,cy,R=4.0,4.35,2.05
nodes=[('Patient prepares','records → brief',MINT),('Brief reaches clinic','QR / share link',AMBER),('Doctor taps confirm','one tap, seconds',TEAL),('Confirmed Case File','travels to next clinic',AMBER),('Accuracy & trust grow','measured, published',MINT),('More patients & clinics','neutral network',TEAL)]
pts=[(cx+R*math.cos(-math.pi/2+i*math.pi/3),cy+R*0.95*math.sin(-math.pi/2+i*math.pi/3)) for i in range(6)]
for i in range(6):
    a=pts[i]; b=pts[(i+1)%6]; dx,dy=b[0]-a[0],b[1]-a[1]; d=math.hypot(dx,dy); u=(dx/d,dy/d)
    arrow(s,a[0]+u[0]*0.75,a[1]+u[1]*0.75,b[0]-u[0]*0.75,b[1]-u[1]*0.75,LINE if False else MUTE_D,2)
for (h,b,c),(x,y) in zip(nodes,pts):
    oval(s,x-0.65,y-0.65,1.3,fill=c); text(s,x-0.62,y-0.4,1.24,0.8,[[(h,{'bold':True,'size':9.5,'color':INK if c!=TEAL else WHITE})],[(b,{'size':8,'color':INK if c!=TEAL else WHITE})]],align='c',anchor='m',ls=0.95)
oval(s,cx-0.8,cy-0.8,1.6,fill=INK); mark(s,cx-0.22,cy-0.5,1.0,True)
for i,(h,b) in enumerate([('Why it compounds','Every confirmation is a labelled example on Indian records. Accuracy rises; the clinic sees measured time saved; the patient carries more trust.'),('Why it is hard to copy','It needs a neutral network of clinics and patient consent. Doctor-side vendors and US chatbots do not have both.'),('What must be true','Doctors will tap. Patients will consent. We can measure it honestly. All three are tests in the first 9 months.')]):
    y=2.0+i*1.6; card(s,7.9,y,4.85,1.45); text(s,8.1,y+0.12,4.5,0.3,h,12.5,True,TEAL); text(s,8.1,y+0.5,4.5,0.95,b,10.5,color=INK,ls=1.0)
notes(s,"Bezos flywheel. The key arrow is 'Doctor taps confirm': it converts a free preparation tool into a clinician-confirmed asset. The Confirmed Case File is built but switched off until consent, validation and counsel gates close.")

# 10 GTM
s=S(PAPER,False,'Hypotheses to test; CAC and conversion are unmeasured. NMC advertising guidelines (reported Oct 2026) reportedly ban paid rankings; counsel to confirm.')
title(s,'Customer acquisition','Distribution first: acquire patients where the need is born, at the clinic desk.',False,w=11.5,size=26)
fun=[('Clinic QR scanned','patients at the desk',5.8),('Signup + free report','first brief in minutes',4.6),('Paid pack','assumed 5–20% convert',3.4),('Family / repeat','caregivers buy 3 or 10',2.5)]
for i,(a,b,w_) in enumerate(fun):
    y=2.1+i*1.05; x=0.6+(5.8-w_)/2
    rect(s,x,y,w_,0.9,[TEAL,MINT,AMBER,GOLD][i],rad=0.12); text(s,x,y+0.08,w_,0.4,a,13,True,INK if i else WHITE,align='c'); text(s,x,y+0.46,w_,0.4,b,10,color=INK if i else WHITE,align='c')
text(s,0.6,6.35,6.2,0.5,'Marginal patient CAC through a clinic ≈ the clinic’s QR cost, not an ad auction (to be measured).',10.5,italic=True,color=MUTE)
card(s,7.0,1.95,5.75,2.55); text(s,7.25,2.05,5.3,0.3,'WHAT WE USE',10,True,TEAL)
bullets(s,7.25,2.45,5.3,['Clinic QR and share link','Hindi + English educational content','Doctor-to-doctor word of mouth after the time-saved proof','Founder-led clinic onboarding in Indore'],11,INK,dot=MINT,gap=4)
card(s,7.0,4.65,5.75,2.2,'FBE9EA','E7B9BF',shadow=False); text(s,7.25,4.75,5.3,0.3,'WHAT WE REFUSE',10,True,RED)
bullets(s,7.25,5.15,5.3,['Paid doctor ranking or “first in nearby care”','Selling patient leads to clinics or labs','Doctor names, testimonials or endorsements in marketing','“AI doctor” positioning'],11,INK,dot=RED,gap=4)
notes(s,"Aman Gupta lens: distribution and brand trust. The clinic QR is a zero-cost, high-intent channel. The refuse list protects the brand AND avoids NMC and consumer-law exposure.")

# 11 COST STRUCTURE
s=S(INK,True,'Source: finance.md section 4 (monthly ESTIMATES; USD 1 = ₹95). Excludes doctor-reviewer fees, legal, CA, marketing, support time.')
title(s,'Cost structure','Capital-light: fixed costs under ₹13,000 a month.',True,w=10,size=28)
text(s,0.6,2.0,6,0.3,'FIXED COSTS PER MONTH (₹, LOW / BASE / HIGH)',10,True,GOLD)
ch=bar_chart(s,0.5,2.2,5.6,4.2,['Low','Base','High'],[('Fixed',[3090,4850,12722])],[MINT],dark=True,fmt='#,##0',gap=70)
color_points(ch,[MINT,GOLD,AMBER])
rows=[('Hosting (Render)','USD 7–25  ≈ ₹665–2,375'),('Database (Supabase Pro, needed for real data)','USD 25–35'),('Push, domain, others','≈ ₹0–125'),('Variable: AI per case','₹3–46 (₹6–17 base)'),('Variable: reminders per message','₹0.12–0.49'),('Not yet costed','Doctor reviewers, legal, CA, marketing, support')]
for i,(a,b) in enumerate(rows):
    y=2.0+i*0.75; rect(s,6.5,y,6.25,0.65,INK2,'2C4A45',0.75,rad=0.1); text(s,6.7,y,3.5,0.65,a,10.5,True,WHITE,anchor='m'); text(s,10.1,y,2.55,0.65,b,10,color=GOLD if i<5 else RED,anchor='m',align='r')
notes(s,"The honest gap: legal and CA and doctor-reviewer costs are blank. Founder to fill. Even doubling the fixed number, the model stays light - the real cost risk is AI output tokens and conversion.")

# 12 ROADMAP
s=S(DEEP,True,'Phasing from company plan-90-days, recommendation.md and borrow-and-differentiate.md. Dates are estimates.')
title(s,'Expansion roadmap','Prove, then price, then network, then scale.',True,w=9,size=28)
ph=[('PHASE 1','Prove it safe','Gates closed, doctor validation, time-and-motion test on fictional cases','0–3 months',MINT),
('PHASE 2','Prove it useful','5 design-partner clinics, price asked not guessed, clinic seat live','3–9 months',AMBER),
('PHASE 3','Prove it accurate','Consented pilots, Accuracy Ledger edition 1 (est. Mar–Apr 2027), Confirmed Case File on','9–14 months',MINT),
('PHASE 4','Build the network','Nursing homes and international desks, labs, ABDM via partner','14–24 months',AMBER)]
constellation(s,[(1.9+i*3.05,3.35) for i in range(4)],lw=2,alpha=70,r=0.0001,glow=False)
for i,(a,b,c_,t,c) in enumerate(ph):
    x=0.6+i*3.1; oval(s,x+0.9,2.85,1.0,fill=c); text(s,x+0.9,2.85,1.0,1.0,str(i+1),30,True,INK,align='c',anchor='m')
    text(s,x,4.05,2.8,0.3,a,10,True,c,align='c'); text(s,x,4.35,2.8,0.4,b,16,True,WHITE,align='c'); text(s,x+0.1,4.85,2.6,1.2,c_,10.5,color=MUTE_D,align='c',ls=1.05); pill(s,x+0.75,6.05,1.3,0.3,t,INK2,GOLD,9)
notes(s,"We hold back ABDM integration (reported 4-9 months of work) until a clinic partner needs it. Each phase ends with a stop-or-go decision tied to evidence, not the calendar.")

# 13 ILLUSTRATIVE ARR
s=S(PAPER,False,'ILLUSTRATIVE scenario arithmetic, not a forecast. Clinic ₹1,999 gross = ₹1,694 net of GST; blended patient net ₹86.7 / report (Play base).')
title(s,'Three-year scenario','What exit run-rate looks like if the bets pay off.',False,w=9,size=28)
text(s,0.6,2.0,7,0.3,'EXIT ANNUAL RUN-RATE REVENUE (₹ LAKH, NET OF GST AND STORE FEES)',10,True,AMBER)
ch=bar_chart(s,0.5,2.2,7.2,4.3,['Year 1 exit · ₹15 L','Year 2 exit · ₹82 L','Year 3 exit · ₹287 L'],[('Clinic seats',[10.2,50.8,162.6]),('Patient reports',[5.2,31.2,124.8])],[TEAL,AMBER],kind='stack',legend=True,labels=False,gap=60)
rows=[('Year 1','50 clinics · 500 paid reports / month → ₹15 lakh'),('Year 2','250 clinics · 3,000 reports / month → ₹82 lakh'),('Year 3','800 clinics · 12,000 reports / month → ₹2.9 Cr')]
for i,(a,b) in enumerate(rows):
    y=2.1+i*1.0; card(s,8.1,y,4.65,0.88); pill(s,8.25,y+0.24,0.95,0.4,a,AMBER if i%2==0 else TEAL,INK if i%2==0 else WHITE,10); text(s,9.35,y+0.05,3.3,0.8,b,10.5,color=INK,anchor='m',ls=1.0)
card(s,8.1,5.15,4.65,1.5,SOFTAMB,'E8C98C',shadow=False); text(s,8.3,5.2,4.3,1.4,'We are deliberately modest. A small, high-margin, trusted base beats a loud, loss-making one. Upside lives in network and labs, which are not in these numbers.',10.5,anchor='m',ls=1.05)
notes(s,"Ashneer lens: no hockey stick. Year-3 exit ₹2.9 Cr is enough to prove a repeatable motion and raise a seed on evidence. Clinic net per seat: 1,999/1.18 = ₹1,694 a month = ₹20,328 a year. Year-1 clinic ARR: 50 x 20,328 = ₹10.2 lakh.")

# 14 MUST BELIEVE
s=S(INK,True,'Kill criteria are our proposal for the founder to set. Targets are placeholders until measured.')
title(s,'What you must believe','Seven bets, each able to prove us wrong.',True,w=10,size=27)
bets=[('Doctors save time','Stopwatch test: key facts found faster with the brief','No measurable saving → rethink clinic door'),
('Doctors will tap confirm','One tap in seconds, used on most briefs','Low usage → drop Confirmed Case File as moat'),
('Patients pay','Free→paid conversion of 5–20% (assumed)','Under 3% → fix value or price'),
('Cost holds','AI cost per case stays under ₹17 base','Over ₹40 → route or change model'),
('Accuracy is good enough','Measured on consented Indian records, published','Poor → no external claims, fix first'),
('Clinics pay','₹999–1,999 / month validated by asking','Below ₹500 → re-segment'),
('Regulation allows it','Counsel confirms “preparation” boundary','Device classification → narrow scope')]
for i,(a,b,c) in enumerate(bets):
    y=1.95+i*0.7; rect(s,0.6,y,12.15,0.62,INK2,'2C4A45',0.75,rad=0.1)
    text(s,0.8,y,2.7,0.62,a,11.5,True,GOLD,anchor='m'); text(s,3.6,y,4.7,0.62,b,10.5,color=WHITE,anchor='m'); text(s,8.5,y,4.2,0.62,c,10.5,color=RED if False else 'F2A3AE',anchor='m')
text(s,3.6,1.62,4,0.3,'MEASURE',9,True,MUTE_D); text(s,8.5,1.62,4,0.3,'KILL / CHANGE IF',9,True,MUTE_D)
notes(s,"Elon first-principles: list the assumptions, then try to break them cheaply and fast. Every bet maps to a test in the 18-month plan. The right column is what keeps the company honest.")

# 15 INTEGRITY & REGULATION
s=S(DEEP,True,'Sources: DPDP Rules 13 Nov 2025; SAHI/BODH launch Feb 2026 (PIB); CDSCO draft AI-software rules Oct 2025. Counsel must confirm; not legal advice.')
title(s,'Trust is the business','Compliance is the moat, and the calendar is already running.',True,w=10.5,size=27)
text(s,0.6,1.75,12,0.35,'Also new: SAHI and BODH (Feb 2026) to guide and validate health AI; CDSCO draft rules for AI software (Oct 2025). Stay on the “preparation” side.',11,color=GOLD)
tl=[('13 Nov 2025','DPDP Rules notified',MINT),('13 Nov 2026','Consent-manager rules start',AMBER),('13 May 2027','Core duties apply: notice, consent, security, breach',MINT)]
safe=True
line(s,1.2,3.0,12.2,3.0,MUTE_D,2)
for i,(d,t,c) in enumerate(tl):
    x=1.8+i*4.85; oval(s,x-0.18,2.82,0.36,fill=c); text(s,x-1.2,2.2,2.4,0.4,d,13,True,c,align='c'); text(s,x-1.4,3.3,2.8,0.7,t,10.5,color=WHITE,align='c',ls=1.0)
for i,(h,b,c) in enumerate([('We will not',['sell or share patient data','take referral or lead fees','claim accuracy we have not measured','diagnose, prescribe or advise treatment'],RED),('We will',['keep real data off until three gates close','publish limits and failure modes','let people delete their data','run a written clinical safety case'],MINT)]):
    x=0.6+i*6.2; rect(s,x,4.25,5.95,2.4,INK2,c,1.5,rad=0.14); text(s,x+0.3,4.35,5.3,0.3,h.upper(),11,True,c); bullets(s,x+0.3,4.8,5.4,b,11,WHITE,dot=c,gap=3)
notes(s,"Health data is SPDI until DPDP duties start (around May 2027). Our rule: design to the stricter future standard now. Open gates: AI-provider zero-data-retention evidence, counsel brief, Play health declaration.")

# 17 GLOSSARY
s=S(PAPER)
title(s,'Plain-English glossary','Every hard word in this deck, in one line.',False,w=9,size=28)
terms=[('Unit economics','Does one sale make or lose money? Price minus the cost of serving it.'),
('Contribution','Money left after variable costs, fixed costs and AI cost. Before tax.'),
('Seat','One clinic’s monthly subscription, like a phone plan.'),
('Fair use','A sensible monthly limit of briefs included in a seat.'),
('Routed plan','Ask only the few relevant AI specialists, not all 51. Cheaper.'),
('Net received','Money we keep after GST, store fee and refunds.'),
('Run-rate (ARR)','Today’s monthly revenue, multiplied to a yearly figure.'),
('CAC','Customer acquisition cost: what it costs to win one customer.'),
('Flywheel','A loop where each turn makes the next turn easier.'),
('Kill criteria','The number that tells us to stop or change a plan.'),
('ABDM / ABHA','India’s digital health system and the health ID that links records.'),
('DPDP Act','India’s privacy law: you must ask clearly before using someone’s data.')]
for i,(a_,b_) in enumerate(terms):
    x=0.6+(i%3)*4.1; y=1.95+(i//3)*1.2
    card(s,x,y,3.9,1.05); text(s,x+0.2,y+0.1,3.5,0.3,a_,12.5,True,TEAL); text(s,x+0.2,y+0.42,3.5,0.65,b_,10.5,color=INK,ls=1.0)

# 18 SOURCES
s=S(PAPER)
title(s,'Appendix','Sources and status of every number.',False,w=9,size=28)
src=[('Rohini pricing','docs/credits.md: Free, ₹99, ₹499, ₹1,399; GST included; Razorpay / Play Billing.'),
('Unit economics','company/finance.md (23 Nov 2026): output tokens, conversion, fees ASSUMED; model prices unverified.'),
('Clinic pricing','company/strategy/recommendation.md: seat + patient credits; ₹1,999 is a placeholder.'),
('Competitors, moat','company/strategy/borrow-and-differentiate.md; YourStory Nov 2025 (Eka Care).'),
('National health data','NSS 80th round (Apr 2026); NHA 2021-22; NMC via Parliament 2025; Health Dynamics of India 2022-23; PIB Sep 2026; Budget 2026-27.'),
('Digital and AI','ABDM Jul 2026; IAMAI-Kantar; Elsevier 2025/26; BCG via The Week Apr 2026; OpenAI Jan 2026; Parliament Aug 2025 (NCD screening).'),
('Market and money','IMARC, Ken Research, MarkNtel, CARE Ratings (diagnostics); Ministry of Tourism 2026; Inc42, Venture Intelligence (funding).'),
('Rules','DPDP Rules 13 Nov 2025; SAHI/BODH Feb 2026; CDSCO draft AI-software rules Oct 2025. Counsel to confirm.'),
('Scenario numbers','Computed in this deck from stated assumptions; illustrative, not forecasts.')]
for i,(a_,b_) in enumerate(src):
    col=i%2; row=i//2; x=0.6+col*6.15; y=1.95+row*0.95
    text(s,x,y,5.9,0.3,a_,11.5,True,TEAL); text(s,x,y+0.3,5.9,0.65,b_,10,color=INK,ls=1.0)
prs.save('../business/Rohini-AI_Business-Model-Deck.pptx'); print('saved',n[0])
