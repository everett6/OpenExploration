#pragma once
// Geometric event input. Closed endpoints in integer microseconds.
// Results outside the local, owner-only files contain counts and lengths only.
#include <algorithm>
#include <array>
#include <cstdint>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <exception>
#include <filesystem>
#include <fstream>
#include <functional>
#include <iostream>
#include <limits>
#include <map>
#include <numeric>
#include <queue>
#include <set>
#include <sstream>
#include <stdexcept>
#include <string>
#include <tuple>
#include <unordered_map>
#include <unordered_set>
#include <vector>
#include <chrono>
using namespace std;
using I=long long;
using Pair=pair<I,I>;
using Blocks=vector<Pair>;
using Mask=vector<unsigned char>;
constexpr I S=1000000LL,H=259200*S,W=30*S,F=86400*S-W;
#ifndef POPULATION
#define POPULATION 187683
#endif
constexpr int N=POPULATION,L=75;
constexpr array<int,5> sizes{{12,16,18,22,35}};
constexpr array<int,8> widths{{0,5,10,15,20,25,30,60}};
void require(bool a,const string& err){if(!a)throw runtime_error(err);}
struct Hit{
    I a,b;
    int id;
    bool operator<(const Hit &o)const{return tie(a,b,id)<tie(o.a,o.b,o.id);}
};
void push(Blocks& a,I l,I r){
    if(l>r)return;
    if(a.empty()||l>a.back().second)a.emplace_back(l,r);
    else a.back().second=max(a.back().second,r);
}
Blocks grow(const Blocks& src,I w){
    if(w==0)return src;
    Blocks y;
    for(auto [a,b]:src)push(y,max(0LL,a-w),min(H-w,b));
    return y;
}
Blocks overlap(const Blocks& a,const Blocks& b){
    Blocks z;
    for(size_t i=0,j=0;i<a.size()&&j<b.size();){
        I l=max(a[i].first,b[j].first),r=min(a[i].second,b[j].second);
        if(l<=r)z.emplace_back(l,r);
        if(a[i].second<b[j].second)++i;else ++j;
    }
    return z;
}
I longest(const Blocks& b){
    I m=-1;for(auto [l,r]:b)m=max(m,r-l);return m;
}
I duration(const Blocks& b){
    I all=0;for(auto [l,r]:b)all+=r-l;return all;
}
struct Line {
    vector<Hit> v;
    vector<I> prefix;
    void prepare(){
        sort(v.begin(),v.end());
        prefix.resize(v.size());I b=-1;
        for(size_t i=0;i<v.size();i++)prefix[i]=b=max(b,v[i].b);
    }
    size_t next(I last)const{
        return upper_bound(v.begin(),v.end(),last,[](I t,const Hit& x){return t<x.a;})-v.begin();
    }
    Blocks intervals(I w,const Mask& omit,bool bg=false)const{
        Blocks out;out.reserve(v.size()/4+1);
        for(const auto& q:v)if(!omit[q.id]&&(!bg||!q.id))
            push(out,max(0LL,q.a-w),min(H-w,q.b));
        return out;
    }
    Blocks restrictTo(const Blocks& xs,I w,const Mask& omit)const{
        Blocks result;
        for(auto [l,r]:xs){
            size_t i=lower_bound(prefix.begin(),prefix.end(),l)-prefix.begin();
            for(;i<v.size()&&v[i].a<=r+w;++i){
                const Hit& q=v[i];if(q.b>=l&&!omit[q.id])push(result,max(q.a-w,l),min(q.b,r));
            }
        }
        return result;
    }
    void reverse_clock(){
        for(auto& q:v){I c=H-q.a;q.a=H-q.b;q.b=c;}
        prepare();
    }
};
struct Touch {int site,direction;I a,b;};
struct Study {
    array<array<Line,35>,3> cal;
    array<int,L> price{};
    vector<int> layer;
    map<string,int> points;
    vector<vector<Touch>> byid;
    int refDrop=0;
    long long catalogRows=0,additionRows=0;
    explicit Study(const string& directory){
        string s;ifstream ids(directory+"/inputs/points.txt");
        for(int i=0;i<35;++i){require(bool(ids>>s),"Point missing");points.emplace(s,i);}
        require(points.size()==35,"Distinct points");
        ifstream f(directory+"/inputs/levels.txt");for(int& q:price)require(bool(f>>q)&&q>=0,"Height price");
        layer.resize(N+1);layer[0]=-1;
        for(int i=1;i<=N;i++)require(bool(f>>layer[i])&&layer[i]>=0&&layer[i]<L,"Position level");
        ifstream d(directory+"/inputs/reference_omission.txt");require(bool(d>>refDrop)&&refDrop>=1&&refDrop<=N,"Reference mark");
    }
    void readfile(const string& file,bool added){
        ifstream f(file);string line;require(bool(getline(f,line)),"Calendar unreadable: "+file);
        if(!line.empty()&&line.back()=='\r')line.pop_back();
        require(line==(added?"id,site_id,direction,start_us,stop_us":"site_id,direction,start_us,stop_us"),"Input schema");
        I m=0;
        while(getline(f,line)){
            const char* p=line.c_str();char* q=nullptr;int id=0;
// RECONSTRUCTED: original lines 126-157 were unreadable in the photo.
            auto number=[&](char stop){I x=strtoll(p,&q,10);require(q!=p&&*q==stop,"Input number: "+line);p=q+1;return x;};
            if(added){id=int(number(','));require(id>0&&id<=N,"Input position");}
            const char* c=strchr(p,',');require(c,"Input site");
            auto site=points.find(string(p,c));require(site!=points.end(),"Unknown site");p=c+1;
            c=strchr(p,',');require(c,"Input direction");string way(p,c);p=c+1;
            require(way=="in"||way=="out","Unknown direction");
            Hit h;h.a=number(',');h.b=number('\0');h.id=id;
            require(h.a>=0&&h.a<=h.b&&h.b<=H,"Input interval");
            cal[way=="out"][site->second].v.push_back(h);++m;
        }
        (added?additionRows:catalogRows)+=m;
    }
    void index(){
        byid.assign(N+1,{});
        for(int d=0;d<2;d++)for(int j=0;j<35;j++)for(auto& h:cal[d][j].v)
            if(h.id)byid[h.id].push_back({j,d,h.a,h.b});
    }
    void prepare(bool reverse_index=false){
        for(int j=0;j<35;j++){
            auto& both=cal[2][j].v;both=cal[0][j].v;
            both.insert(both.end(),cal[1][j].v.begin(),cal[1][j].v.end());
            for(int d=0;d<3;d++)cal[d][j].prepare();
        }
        if(reverse_index)index();
    }
    void reverse_clock(){
        for(auto& way:cal)for(auto& line:way)line.reverse_clock();
        if(!byid.empty())index();
    }
    Blocks outages(int n,int d,I w,const Mask& omit,bool bg=false)const{
        // RECONSTRUCTED: original lines 159-160, same start as Control::outages.
        Blocks result{{0,H-w}};
        vector<int> order(n);iota(order.begin(),order.end(),0);
        sort(order.begin(),order.end(),[&](int x,int y){return cal[d][x].v.size()<cal[d][y].v.size();});
        for(int i:order){
            if(result.empty())break;
            if(!bg&&result.size()<64)result=cal[d][i].restrictTo(result,w,omit);
            else result=overlap(result,cal[d][i].intervals(w,omit,bg));
        }
        return result;
    }
};
struct Stats {
    int pass=0,once=0,rolling=0,instant=0,daily=0,sep=0,joint=0;
    I first=-1,second=-1,same=-1;
    I total=0;
    int components=0;
};
struct Control {
    const Study& a;
    array<array<Blocks,35>,3> b;
    explicit Control(const Study& a_,const Mask& omit,bool bg=false):a(a_){
        for(int d=0;d<3;d++)for(int j=0;j<35;j++)b[d][j]=a.cal[d][j].intervals(0,omit,bg);
    }
    Blocks outages(int n,int d,I w)const{
        Blocks result{{0,H-w}};
        vector<int> order(n);iota(order.begin(),order.end(),0);
        sort(order.begin(),order.end(),[&](int x,int y){return b[d][x].size()<b[d][y].size();});
        for(int j:order){
            if(result.empty())break;
            if(w)result=overlap(result,grow(b[d][j],w));else result=overlap(result,b[d][j]);
        }
        return result;
    }
    Stats stats(int n,I w)const{
        Stats x;
        for(int d=0;d<2;d++){
            auto any=outages(n,d,W);
            I gap=longest(any);
            x.once+=gap<H-W;x.rolling+=gap<F;
            x.instant+=outages(n,d,0).empty();
            for(int j=0;j<n;j++)x.daily+=(longest(grow(b[d][j],W))<F);
            auto cut=outages(n,d,w);x.sep+=cut.empty();
            (d?x.second:x.first)=longest(cut);
        }
        auto both=outages(n,2,w);x.joint=both.empty();x.components=int(both.size());x.total=duration(both);x.same=longest(both);
        x.pass=(x.daily==2*n&&x.joint&&x.instant==2);
        return x;
    }
};
int lost(const Mask&m){return int(count(m.begin()+1,m.end(),1));}
void printMask(const string& path,const Mask& m){
    require(!m[0],"Catalog omitted");ofstream out(path);require(bool(out),"Failed output");
    for(int i=1;i<=N;++i)if(m[i])out<<i<<'\n';
    require(bool(out),"Short mask write");
}
Mask readMask(const string& path){
    Mask result(N+1);ifstream f(path);require(bool(f),"Cannot read omission file");int i;
    while(f>>i){require(i>0&&i<=N&&!result[i],"Bad or repeated omission");result[i]=1;}
    require(f.eof(),"Unreadable omission");return result;
}
