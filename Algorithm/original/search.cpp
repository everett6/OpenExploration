#include "calendar.hpp"
#include <random>
// Direction 2 means one site must have both alternatives. A phase is
// a vector of all required directions, one network-wide pass per entry.
struct Rule {
    int n; string mode; I w;
    vector<int> tests;
    bool per_path;
    Rule(int points,const string& kind,int width):n(points),mode(kind),w(width*S){
        require(n>=1&&n<=35&&w>=0&&w<=60*S,"Rule settings");
        if(kind=="joint")tests={2};
        else if(kind=="separate"||kind=="immediate"||kind=="point")tests={0,1};
        else require(kind=="rolling"||kind=="once","Unknown service");
        if(kind=="point"||kind=="immediate")w=0;
        per_path=(kind=="joint"||kind=="separate"||kind=="point");
    }
};
struct HitSet {
    vector<int> id;
    bool catalog=false;
    I next=H+1;
};
HitSet active(const Line& l,I t,I w,const Mask& skip,const vector<int>*layer=nullptr,const array<int,L>*prices=nullptr){
    auto denied=[&](int x){return skip[x]||(x&&layer&&(*prices)[(*layer)[x]]<=0);};
    size_t end=l.next(t+w);
    HitSet u;
    for(size_t i=end;i>0&&l.prefix[i-1]>=t;--i){
        const auto &e=l.v[i-1];
        if(e.b<t||denied(e.id))continue;
        if(!e.id){u.catalog=true;return u;}
        u.id.push_back(e.id);
    }
    for(size_t i=end;i<l.v.size();++i)if(!denied(l.v[i].id)){u.next=l.v[i].a-w;break;}
    sort(u.id.begin(),u.id.end());u.id.erase(unique(u.id.begin(),u.id.end()),u.id.end());
    return u;
}
// Make a single path open at t and optionally extend its useful lifetime.
// Jump to the first instant when the chosen open interval can end.
struct Repair {
    vector<int> ids;
    I reach=-1;
    double score=1e90;
};
Repair bestSite(const Study& a,const Rule& policy,int d,I t,I final,const Mask& removed,int style){
    Repair winner;I w=policy.w;
    for(int j=0;j<policy.n;j++){
        const auto &site=a.cal[d][j];
        auto opt=active(site,t,w,removed);
        if(opt.catalog)continue;
        if(opt.id.empty())return {{},opt.next,0};
        I reach=opt.next;
        // The next occurrence of an already removed mark need not end service.
        if(reach<=final){
            auto start=site.next(t+w);
            while(start<site.v.size()&&(removed[site.v[start].id]||
                  binary_search(opt.id.begin(),opt.id.end(),site.v[start].id)))++start;
            reach=start==site.v.size()?H+1:site.v[start].a-w;
        }
        double count=double(opt.id.size());
        double useful=double(min(reach,final+1)-t)/S;
        double score=style==0?count:(style==1?count/(1.+useful):count/(2.+sqrt(useful)));
        if(score<winner.score||(score==winner.score&&reach>winner.reach))winner={std::move(opt.id),reach,score};
    }
    return winner;
}
bool clearNetwork(const Study& a,const Rule& policy,Mask& removed,vector<int>& seq,int style){
    for(int d:policy.tests){
        auto blocked=a.outages(policy.n,d,policy.w,removed);
        for(auto [left,right]:blocked){
            I t=left;
            while(t<=right){
                auto choice=bestSite(a,policy,d,t,right,removed,style);
                if(choice.reach<0)return false;
                for(int z:choice.ids){require(z&&!removed[z],"Repeated deletion");removed[z]=1;seq.push_back(z);}
                require(choice.reach>t,"Search stalled");
                t=choice.reach;
            }
        }
    }
    return true;
}
bool validNetwork(const Study& a,const Rule& policy,const Mask& removed){
    for(int d:policy.tests)if(!a.outages(policy.n,d,policy.w,removed).empty())return false;
    return true;
}
// Restoring one position can only spoil times in one of its own contact
// ranges. Explicitly intersect those ranges with the other site's closures.
bool canRestore(const Study& a,const Rule& p,int z,const Mask& omit){
    for(const auto& c:a.byid[z]){
        if(c.site>=p.n)continue;
        int d=p.mode=="joint"?2:c.direction;
        Blocks danger{{max(0LL,c.a-p.w),min(H-p.w,c.b)}};
        for(int j=0;j<p.n&&!danger.empty();++j)if(j!=c.site)
            danger=a.cal[d][j].restrictTo(danger,p.w,omit);
        if(!danger.empty())return false;
    }
    return true;
}
void prune(const Study& a,const Rule& p,Mask& m,vector<int> seq,int style){
    if(style==0)reverse(seq.begin(),seq.end());
    if(style==2)sort(seq.begin(),seq.end(),[&](int l,int r){
        return make_pair(a.byid[l].size(),l)<make_pair(a.byid[r].size(),r);});
    for(int z:seq)if(m[z]){
        m[z]=0;
        if(!canRestore(a,p,z,m))m[z]=1;
    }
}
// Find a new 30-second opportunity by sweeping active blockers at every
// change of membership in the chosen interval. Calendar contacts are closed.
struct GapChoice {int cost=INT32_MAX;I width=0;I twice=0;vector<int> ids;};
GapChoice gapMinimum(const Line& line,const Mask& removed,I lo,I hi){
    vector<pair<I,int>> events;
    size_t pos=lower_bound(line.prefix.begin(),line.prefix.end(),lo)-line.prefix.begin();
    for(;pos<line.v.size()&&line.v[pos].a-W<=hi;++pos){
        const auto& h=line.v[pos];if(removed[h.id]||h.b<lo)continue;
        events.emplace_back(max(lo,h.a-W),h.id+1);
        events.emplace_back(min(hi,h.b),-h.id-1);
    }
    sort(events.begin(),events.end());
    map<int,int> counts;
    GapChoice ans;
    auto sample=[&](I left,I right){
        if(left>=right||counts.count(0))return;
        int k=int(counts.size());
        if(k<ans.cost||(k==ans.cost&&(right-left>=ans.width))){
            ans.cost=k;ans.width=right-left;ans.twice=left+right;
            ans.ids.clear();for(auto pair:counts)ans.ids.push_back(pair.first);
        }
    };
    I last=lo;
    for(size_t k=0;k<events.size();){
        I t=events[k].first;
        sample(last,t);
        while(k<events.size()&&events[k].first==t){
            int val=events[k++].second,tag=abs(val)-1;
            counts[tag]+=val>0?1:-1;
            if(!counts[tag])counts.erase(tag);
        }
        last=t;
    }
    sample(last,hi);
    return ans;
}
bool service(const Study& a,const Rule& p,Mask& omit,vector<int>& seq,int style){
    // Enforce the earliest outstanding complete day. Each new
    // opportunity is permanent. Repeat until all rolling days pass.
    for(int d=0;d<2;++d)for(int index=0;index<(p.per_path?p.n:1);++index){
        int reps=0;
        I target=p.mode=="once"?H-W:F;
        for(;;){
            Blocks bad=p.per_path?a.cal[d][index].intervals(W,omit):a.outages(p.n,d,W,omit);
            auto it=find_if(bad.begin(),bad.end(),[&](Pair b){return b.second-b.first>=target;});
            if(it==bad.end())break;
            if(++reps>10000)throw runtime_error("Recheck day repair");
            I l=it->first,r=it->second;
            GapChoice choice;
            I left=l,right=l+target;
            if(r-l<2*target)left=max(l,r-target);
            else left=l+target*(style==1?7:4)/10;
            for(int attempt=0;attempt<2;attempt++){
                if(attempt&&choice.cost!=INT32_MAX)break;
                for(int j=p.per_path?index:0;j<(p.per_path?index+1:p.n);++j){
                    auto trial=gapMinimum(a.cal[d][j],omit,attempt?l:left,right);
                    if(trial.cost<choice.cost||(choice.cost==trial.cost&&trial.width>choice.width))choice=std::move(trial);
                }
            }
            if(choice.cost==INT32_MAX)return false;
            require(choice.cost>0,"Repair must introduce a new opportunity");
            for(int z:choice.ids){require(z>0&&!omit[z],"Illegal daily deletion");omit[z]=1;seq.push_back(z);}
        }
    }
    return true;
}
bool validDay(const Study& a,const Rule& p,const Mask& omit,int z=0){
    if(p.per_path){
        if(!z){
            for(int j=0;j<p.n;j++)for(int d=0;d<2;d++)if(longest(a.cal[d][j].intervals(W,omit))>=F)return false;
        }else{
            int done[2][35]={};
            for(const auto& c:a.byid[z])if(c.site<p.n&&!done[c.direction][c.site]++)
                if(longest(a.cal[c.direction][c.site].intervals(W,omit))>=F)return false;
        }
    }else{
        for(int d=0;d<2;d++)if(longest(a.outages(p.n,d,W,omit))>=(p.mode=="once"?H-W:F))return false;
    }
    return true; // RECONSTRUCTED: original line 186.
}
bool design(const Study& a,const Rule& p,Mask& omit,int style){
    vector<int> chosen,days;
    if(!clearNetwork(a,p,omit,chosen,style))return false;
    if(!chosen.empty()&&chosen.size()<50000)prune(a,p,omit,chosen,style);
    if(!service(a,p,omit,days,style))return false;
    reverse(days.begin(),days.end());
    for(int id:days){
        omit[id]=0;
        if(!validDay(a,p,omit,id))omit[id]=1;
    }
    require(validNetwork(a,p,omit)&&validDay(a,p,omit),"Failed design replay");
    return true;
}
struct Charge {
    Mask paid=Mask(N+1);
    array<int,L> quota;
    int net=0,day=0;
    // One unit per group. A mark belongs to only one group. A changed height
    // can repair at most the number of charged groups that touch it.
    explicit Charge(const Study& a):quota(a.price){}
    void record(const Study& a,const vector<int>& ids,bool daily){
        require(!ids.empty(),"Empty unit");
        array<int,L> seen{};
        for(int id:ids){
            require(id&&!paid[id],"Duplicate charge");
            paid[id]=1;int l=a.layer[id];
            if(!seen[l]++){require(quota[l]>0,"Exhausted height");--quota[l];}
        }
        if(daily)++day;else ++net;
    }
};
void chargeNetwork(const Study& a,const Rule& policy,Charge& p,int style){
    for(int d:policy.tests){
        auto failures=a.outages(policy.n,d,policy.w,p.paid);
        for(auto [left,right]:failures){
            I t=left;
            while(t<=right){
                I adv=t;vector<int> units;
                for(int j=0;j<policy.n;++j){
                    auto hit=active(a.cal[d][j],t,policy.w,p.paid,&a.layer,&p.quota);
                    if(hit.catalog)continue;
                    if(hit.id.empty()){
                        adv=max(adv,hit.next);
                        if(adv>right)break;
                        continue;
                    }
                    if(adv>t)continue;
                    int best=hit.id.front();
                    auto value=[&](int id){
                        return make_tuple(style==2?-int(a.byid[id].size()):0,p.quota[a.layer[id]],style==1?-id:id);
                    };
                    for(int id:hit.id)if(value(id)>value(best))best=id;
                    units.push_back(best);
                }
                if(adv>t){t=adv;continue;}
                if(units.empty())throw runtime_error("Background obstruction in charge calculation");
                sort(units.begin(),units.end());units.erase(unique(units.begin(),units.end()),units.end());
                p.record(a,units,false);
            }
        }
    }
}
// Collect a certified obstruction of a complete rolling day. No mark
// already used by other witnesses can contribute. Return a sufficient subset.
bool chargeOneDay(const Study& a,const Line& l,Charge& p){
    const auto available=[&](int i){return !i||(!p.paid[i]&&p.quota[a.layer[i]]>0);};
    Blocks mask;
    for(auto &q:l.v)if(available(q.id))push(mask,max(0LL,q.a-W),min(H-W,q.b));
    auto it=find_if(mask.begin(),mask.end(),[](Pair r){return r.second-r.first>=F;});
    if(it==mask.end())return false;
    I from=it->first,end=from+F;
    vector<int> ids;
    size_t j=0;
    while(from<end){
        int id=-1;I best=from;
        while(j<l.v.size()&&l.v[j].a-W<=from){
            const auto& h=l.v[j++];
            if(available(h.id)&&h.b>best){best=h.b;id=h.id;}
        }
        require(id!=-1&&best>from,"Insufficient day coverage");
        if(id)ids.push_back(id);
        from=best;
    }
    sort(ids.begin(),ids.end());ids.erase(unique(ids.begin(),ids.end()),ids.end());
    require(!ids.empty(),"Background-only day obstruction");
    p.record(a,ids,true);
    return true;
}
void chargeDays(const Study& a,const Rule& p,Charge& c){
    if(!p.per_path)return;
    for(int j=0;j<p.n;++j)for(int d=0;d<2;++d)
        while(chargeOneDay(a,a.cal[d][j],c)){}
}
pair<int,int> proof(const Study& a,const Rule& p,int style){
    Charge c(a);if(style==1)chargeDays(a,p,c);
    chargeNetwork(a,p,c,style);
    chargeDays(a,p,c);
    return {c.net,c.day};
}
bool qualifies(const Stats& s,const Rule& p){
    if(p.mode=="once")return s.once==2;
    if(s.rolling<2)return false;
    if(p.mode=="rolling")return true;
    if(s.instant<2)return false;
    if(p.mode=="immediate")return true;
    if(s.daily!=2*p.n)return false;
    if(p.mode=="point")return true;
    if(p.mode=="separate")return s.sep==2;
    return s.joint;
}

#ifndef PASS_EMBED
int main(int argc,char**argv){
 try{
    if(argc!=9&&argc!=10)throw runtime_error("search PRIVATE CATALOG ADDITIONS TASKS OUTPUT inner|outer PASS_STYLE REVERSE [SEEDS]"); // ADDED: SEEDS
    string home=argv[1],root=argv[5],side=argv[6];int style=stoi(argv[7]);bool rev=stoi(argv[8]);
    require(side=="inner"||side=="outer","Side");
    Study a(home);a.readfile(argv[2],false);a.readfile(argv[3],true);
    a.prepare(true);
    if(rev)a.reverse_clock();
    Control background(a,Mask(N+1),true);
    ifstream in(argv[4]);require(bool(in),"Job list");
    int n,width;string mode,code;Mask empty(N+1);
    cout<<"case_id,side,background_ok,net_cost,day_cost,total_cost,wall_s\n";
    while(in>>code>>n>>mode>>width){
        auto start=chrono::steady_clock::now();Rule p(n,mode,width);
        auto s=background.stats(n,p.w);
        bool ok=qualifies(s,p);
        int net=-1,day=-1,all=-1;
        if(ok){
            if(side=="inner"){
                tie(net,day)=proof(a,p,style);all=net+day;
            }else{
                Mask m(N+1);
                if(argc==10)m=readMask(string(argv[9])+"/"+code+".txt"); // ADDED: start from the integer solver's omissions
                if(!design(a,p,m,style))throw runtime_error("No design "+code);
                all=lost(m);
                printMask(root+"/"+code+".txt",m);
            }
        }
        cout<<code<<','<<side<<','<<ok<<','<<net<<','<<day<<','<<all<<','
            <<chrono::duration<double>(chrono::steady_clock::now()-start).count()<<endl;
    }
    require(in.eof(),"Bad task");
 }catch(exception& e){cerr<<e.what()<<'\n';return 1;}
}
#endif
