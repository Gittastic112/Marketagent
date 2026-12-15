"""2,400 deterministic Mock Data comparisons on disjoint train and test IDs.
Shared production scorer. SQL eligibility and chronology have separate integration tests.
"""
from types import SimpleNamespace as Row
from statistics import mean,stdev
import random,math,json
from app.services.brief_relevance import _features, _fit, compare_orders, family
N=200
def single(seed,size,scenario):
    def make(learn):
        r=random.Random((401000 if learn else 501000)+seed)
        rows=[]
        for i in range(size if learn else 20):
            kind=r.choice(['guidance','promotion'])
            word=r.choice(['margin','orders'])
            company=r.randint(1,4)
            priority=r.randint(50,79)
            fast=r.choice(['fast','slow'])
            active=kind=='guidance'
            if scenario=='headline':active=word=='margin'
            if scenario=='drift' and not learn:active=not active
            if scenario=='new_words':active=(word=='margin')
            if scenario=='new_words' and not learn:word={'margin':'profitability','orders':'bookings'}[word]
            p=.8 if active else .2
            if scenario=='noise':p=.5
            if scenario=='priority':p=.85 if priority>=65 else .15
            useful=int(r.random()<p)
            event=Row(id=(10000 if learn else 20000)+i,company_id=company,name='Mock Data',title='Mock Data '+word+' update '+str(i),
                raw_document_id=(10000 if learn else 20000)+i,
                priority=priority,event_type=kind,information_speed=fast,alert_id=30000+i,
                review_status=('useful' if useful else 'not_useful') if learn else 'unreviewed')
            rows.append((event,useful))
        return rows
    train,test=make(True),make(False)
    candidate={e.id:e for e,_ in test}
    truth={e.id:y for e,y in test}
    assert set(candidate).isdisjoint(e.id for e,_ in train)
    assert {family(e) for e,_ in train}.isdisjoint(family(e) for e,_ in test)
    base=sorted(candidate.values(),key=lambda e:(e.priority,e.id),reverse=True)
    report=dict(events=[dict(id=e.id,priority=e.priority,reasons=['Holding']) for e in base])
    examples={e.id:(_features(e),label) for e,label in train}
    fit=_fit(examples)
    simple_ids, learned=compare_orders(report["events"],candidate,examples,fit)
    ranked=[candidate[i["id"]] for i in learned]
    simple=[candidate[i["id"]] for i in simple_ids]
    assert sorted(e.id for e in ranked)==sorted(truth)
    def quality(items):return sum(truth[e.id] for e in items[:5])
    # Every synthetic candidate is a holding, so production rejects any top-five displacement.
    veto = {e.id for e in base[:5]} != {e.id for e in ranked[:5]}
    return [quality(base),quality(simple),quality(ranked),int(fit is not None),int(veto),
            quality(base if veto or not fit else ranked)]
if __name__=='__main__':
    for size in (6,30):
        for scenario in ('type','headline','new_words','noise','priority','drift'):
            scores=[single(i,size,scenario) for i in range(N)]
            base,rule,ml,active,changed,guarded=zip(*scores)
            deltas=[y-x for x,y in zip(base,ml)]
            print(json.dumps(dict(case=scenario,ratings=size,trials=N,default=mean(base),type_rule=mean(rule),learned=mean(ml),
                average_gain=round(mean(deltas),3),paired_se=round(stdev(deltas)/math.sqrt(N),3),
                claim_type="Mock Data",family_overlap=0,guarded_holdings=mean(guarded),
                gain_over_better=round(mean(ml)-max(mean(base),mean(rule)),3),
                fit_available=sum(active),top5_changed=sum(changed),better=sum(x>0 for x in deltas),worse=sum(x<0 for x in deltas))),flush=True)
