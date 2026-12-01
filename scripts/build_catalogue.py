"""Generate the checked-in engineering catalogue from transparent editable rows."""
import json
from pathlib import Path

# id, name, sector, land use, capex, opex, years, cells, life, road, energy/water load,
# productive capacity and annual GDP, innovation, habitat, equity and resilience effects.
ROWS = [
    ("solar","Utility solar","Energy","energy",2.8,.045,3,4,28,False,.018,.2,{"clean":1.5,"gdp":.24,"habitat":-.09}),
    ("storage","Grid storage","Energy","energy",2.2,.08,2,1,17,True,.035,.04,{"energy":.40,"resilience":.45,"innovation":.12}),
    ("grid","Grid efficiency upgrade","Energy","infrastructure",3.1,.07,3,2,30,True,.025,.08,{"energy":.75,"gdp":.21,"resilience":.32}),
    ("district_cooling","District cooling","Infrastructure","infrastructure",2.1,.09,3,2,28,True,.07,1.3,{"energy":.47,"health":.02,"resilience":.40}),
    ("desal","Efficient desalination","Water","infrastructure",3.5,.19,4,2,28,True,.31,1.4,{"water":29,"gdp":.22,"habitat":-.32}),
    ("reuse","Water recycling","Water","infrastructure",2.0,.12,3,2,26,True,.16,.4,{"recycling":22,"habitat":.18,"resilience":.24}),
    ("leaks","Water loss reduction","Water","infrastructure",1.35,.045,2,1,24,True,.025,.1,{"water":15,"resilience":.18}),
    ("hydroponics","Hydroponics cluster","Agriculture","agriculture",1.45,.13,2,3,19,True,.22,3.0,{"food":.075,"gdp":.31,"innovation":.22}),
    ("greenhouse","Greenhouse network","Agriculture","agriculture",1.05,.095,2,3,18,True,.12,4.2,{"food":.061,"gdp":.17,"habitat":-.15}),
    ("food_logistics","Cold-chain and food logistics","Agriculture","economy",1.28,.08,2,2,22,True,.13,.55,{"food":.033,"gdp":.68,"jobs":.007}),
    ("housing","Affordable housing district","Housing","residential",5.3,.16,4,4,48,True,.16,2.7,{"housing":.18,"equity":1.35,"gdp":.64}),
    ("infill","Mixed-income housing","Housing","residential",3.4,.105,3,2,40,True,.13,1.9,{"housing":.105,"equity":.84,"gdp":.78}),
    ("hospital","Regional hospital","Healthcare","infrastructure",4.15,.40,5,2,38,True,.12,1.5,{"health":.26,"jobs":.008,"equity":.82}),
    ("clinics","Primary care network","Healthcare","infrastructure",1.4,.15,2,1,26,True,.06,.55,{"health":.145,"equity":.85,"jobs":.004}),
    ("schools","Public schools","Education","infrastructure",1.55,.14,3,2,32,True,.07,.65,{"education":.16,"equity":.92,"jobs":.005}),
    ("university","Applied science university","Education","innovation",4.9,.32,5,3,42,True,.15,1.5,{"education":.20,"innovation":2.4,"gdp":.65,"jobs":.012}),
    ("training","Vocational education centre","Education","infrastructure",1.3,.115,2,1,26,True,.05,.4,{"education":.115,"innovation":.58,"equity":.55,"jobs":.01}),
    ("metro","Metro extension","Transportation","infrastructure",8.2,.34,6,4,49,True,.27,1.0,{"transport":.37,"gdp":1.36,"equity":1.0,"habitat":.09}),
    ("bus","Electric bus network","Transportation","infrastructure",1.45,.13,2,1,18,True,.10,.4,{"transport":.15,"equity":.58,"gdp":.32}),
    ("walking","Shaded pedestrian corridors","Transportation","infrastructure",.85,.06,2,2,19,True,.045,.3,{"transport":.08,"resilience":.24,"equity":.54,"habitat":.17}),
    ("habitat","Desert habitat reserve","Environment","protected",.72,.032,2,4,50,False,.008,.1,{"habitat":1.65,"resilience":.55}),
    ("wetland","Wetland restoration","Environment","protected",1.25,.07,3,3,36,False,.02,.8,{"habitat":1.82,"resilience":.75,"recycling":1.1}),
    ("drainage","Drainage improvements","Infrastructure","infrastructure",2.75,.105,4,2,36,True,.075,.1,{"resilience":2.0,"gdp":.32}),
    ("culture","Community arts and libraries","Culture","infrastructure",1.6,.12,3,2,32,True,.055,.42,{"equity":1.2,"jobs":.005,"gdp":.27}),
    ("museum","Cultural and visitor district","Culture","economy",3.9,.25,5,3,40,True,.12,1.5,{"equity":.75,"gdp":1.1,"jobs":.009}),
    ("logistics","Trade and logistics hub","Economy","economy",3.65,.165,4,4,32,True,.27,1.52,{"gdp":3.7,"jobs":.033,"habitat":-.44}),
    ("manufacturing","Advanced manufacturing","Economy","economy",4.25,.22,4,4,28,True,.50,5.7,{"gdp":4.6,"jobs":.041,"innovation":.60,"habitat":-.64}),
    ("finance","Business services district","Economy","economy",2.8,.15,3,2,26,True,.13,.74,{"gdp":3.5,"jobs":.023,"innovation":.43}),
    ("tech_park","Technology park","Innovation","innovation",3.25,.19,4,3,24,True,.22,1.3,{"gdp":2.4,"jobs":.018,"innovation":2.7}),
    ("lab","Applied research laboratory","Innovation","innovation",1.52,.18,3,1,21,True,.125,.9,{"innovation":2.35,"gdp":.48,"jobs":.009}),
    ("incubator","Startup incubator","Innovation","innovation",.95,.105,2,1,19,True,.055,.28,{"innovation":1.58,"gdp":.68,"jobs":.008}),
]

catalogue = {}
for code, name, sector, use, capex, opex, duration, cells, life, road, power, water, effects in ROWS:
    catalogue[code] = dict(name=name, sector=sector, use=use, capex=capex, opex=opex,
                           duration=duration, cells=cells, life=life, road=road,
                           max_flood=.82 if code in ("wetland","drainage") else .53,
                           energy_load=power, water_load=water, depreciation=.009,
                           capacity_uncertainty=[.88, 1.12], effects=effects)
path = Path(__file__).resolve().parents[1] / "data" / "catalogue.json"
path.write_text(json.dumps(catalogue, indent=2) + "\n")
