// Project the original or substituted pattern menu onto maximal witness rows.
// ADAPTED: the Branch struct is gone because regional.py swaps the pattern before writing the calendar (as branches.py does),
// the sealed file sizes and paths of the original run are gone, and one direction can be projected as well as both (C4 to C6).
#include "calendar.hpp"
using Term = vector<int>;
using Row = vector<Term>;
struct Event { I when; int site,id; bool leave; };
Row minimal(const vector<map<int,int>>& active){
    Row row,options;
    for(auto& site:active)if(!site.count(0)){
        Term t;for(auto [id,freq]:site)t.push_back(id);options.push_back(std::move(t));
    }
    sort(options.begin(),options.end(),[](auto& a,auto& b){return a.size()==b.size()?a<b:a.size()<b.size();});
    for(auto& g:options){
        bool keep=true;
        for(auto& h:row)if(includes(g.begin(),g.end(),h.begin(),h.end())){keep=false;break;}
        if(keep)row.push_back(std::move(g));
    }
    require(!row.empty()&&!row[0].empty(),"No catalog-open or contested option");
    return row;
}
void project(Study& s,int n,int d,I w,const string& file){
    ofstream out(file);
    require(bool(out),"Unable to write witness rows");
    Mask m(s.layer.size());
    auto fail=s.outages(n,d,w,m);
    int peaks=0,nrows=0;
    for(size_t k=0;k<fail.size();k++){
        auto [l,r]=fail[k];
        vector<Event> events;
        for(int j=0;j<n;j++){
            const auto& line=s.cal[d][j];
            size_t i=lower_bound(line.prefix.begin(),line.prefix.end(),l)-line.prefix.begin();
            for(;i<line.v.size()&&line.v[i].a<=r+w;i++){
                auto h=line.v[i]; if(h.b<l)continue;
                events.push_back({max(l,h.a-w),j,h.id,false});
                events.push_back({min(r,h.b),j,h.id,true});
            }
        }
        sort(events.begin(),events.end(),[](Event a,Event b){return tie(a.when,a.leave)<tie(b.when,b.leave);});
        vector<map<int,int>> active(n);
        set<Row> rows;
        bool rising=false;
        for(auto [t,j,id,end]:events){
            if(!end){
                rising=true;
                ++active[j][id];
                continue;
            }
            if(rising){
                ++peaks;rows.insert(minimal(active));
                rising=false;
            }
            if(!--active[j].at(id))active[j].erase(id);
        }
        nrows+=int(rows.size());
        for(auto& row:rows){
            out<<k;
            for(auto& g:row){
                out<<' ';
                for(size_t i=0;i<g.size();i++)out<<(i?",":"")<<g[i];
            }
            out<<'\n';
        }
    }
    require(bool(out),"Incomplete output");
    cout<<" outages "<<fail.size()<<" distinct "<<nrows<<" peaks "<<peaks<<endl;
}
int main(int argc,char**argv){
    try{
        require(argc>=4,"ranked PRIVATE CATALOG ADDITIONS, then N DIRECTION WIDTH FILE per line of input");
        Study s(argv[1]);s.readfile(argv[2],false);s.readfile(argv[3],true);s.prepare();
        int n,d,w;string file;
        while(cin>>n>>d>>w>>file){
            require(n>=1&&n<=35&&d>=0&&d<=2&&w>=0&&w<=60,"Arguments");
            cout<<"points "<<n<<" direction "<<d<<" width "<<w;
            project(s,n,d,w*S,file);
        }
    }catch(exception& e){cerr<<e.what()<<endl;return 1;}
    return 0;
}
