// Streaming exporter for geometric, circular placements. No catalog objects.
#include <cmath>
#include <charconv>
#include <cstring>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>
#include <zlib.h>
using namespace std;
struct Csv {
    gzFile f;
    char data[1024*128];
    char* at=data;
    explicit Csv(const char* name):f(gzopen(name,"wb1")){
        if(!f) throw runtime_error("Cannot open output");
        gzbuffer(f,1024*256);
    }
    void flush(){
        if(at!=data && gzwrite(f,data,unsigned(at-data))!=at-data) throw runtime_error("Write failure");
        at=data;
    }
    void close(){
        flush(); const int rc=gzclose(f); f=nullptr;
        if(rc!=Z_OK) throw runtime_error("gzip finish failed");
    }
    ~Csv(){ if(f) gzclose(f); }
    inline void add(const string &s){ memcpy(at,s.data(),s.size());at+=s.size(); }
    inline void comma(){ *at++=','; }
    inline void integer(long long i){ at=to_chars(at,at+24,i).ptr; }
    inline void num(double d,int precision=9){
        static const long long mult[]={1,10,100,1000,10000,100000,1000000,10000000,100000000,1000000000};
        long long scale=mult[precision], value=llround(d*scale);
        if(value<0){ *at++='-'; value=-value; }
        integer(value/scale);
        long long frac=value%scale;
        if(!frac) return;
        *at++='.';
        char* end=at+precision;
        char* pos=end;
        while(pos>at){ *--pos=char('0'+frac%10); frac/=10; }
        while(end>at && end[-1]=='0')--end;
        at=end;
    }
};
static double wrap(double d){
    d=fmod(d,360.0); if(d<0) d+=360;
    return d>=359.9999999995?0:d;
}
int main(int argc,char**argv){
    try{
        if(argc!=2) throw runtime_error("Missing output");
        ios::sync_with_stdio(false);cin.tie(nullptr);
        const double rad=acos(-1.)/180.,Re=6378.135,mu=398600.8;
        string epoch; int layers; long long ntotal;
        if(!(cin>>epoch>>layers>>ntotal) || layers<0 || ntotal<layers) throw runtime_error("Invalid input header");
        if(epoch=="-")epoch.clear();
        if(epoch.size()>32 || epoch.find(',')!=string::npos) throw runtime_error("Timestamp");
        Csv w(argv[1]);
        w.add("id,layer,altitude_km,orbit,slot,node_deg,inclination_deg,phase_deg,x_km,y_km,z_km,period_s,pattern_id,local_index,p_planes,q_slots,f_twist,epoch_utc\n");
        long long count=0;
        for(int j=0;j<layers;j++){
            int layer,p,q,twist,n,bytes; double h,inc,node0,phase0;string pat;
            if(!(cin>>layer>>h>>inc>>p>>q>>twist>>pat>>n>>node0>>phase0>>bytes) ||
              p<1||q<1||1LL*p*q>200000000||twist<0||twist>=p||n<1||n>p*q||n>ntotal-count||
              pat.size()>96||pat.front()=='-'||pat.find_first_not_of("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_.-")!=string::npos||
              layer<0||!(h>=0&&h<=10000)||!(inc>=0&&inc<=180)||!isfinite(node0)||!isfinite(phase0)||
              bytes!=(n==p*q?0:(p*q+7)/8)||cin.get()!='\n') throw runtime_error("Layer record");
            vector<unsigned char> bits(bytes);
            if(bytes && !cin.read(reinterpret_cast<char*>(bits.data()),bytes)) throw runtime_error("Truncated mask");
            if(bytes && p*q%8 && bits.back()>>(p*q%8)) throw runtime_error("Nonzero mask padding");
            const double r=Re+h, period=360*rad*sqrt(r*r*r/mu);
            double ci=cos(inc*rad),si=sin(inc*rad),cn=0,sn=0,node=0;
            int prev=-1;
            long long prevcount=count;
            for(int m=0;m<p*q;m++){
                if(bytes && !(bits[m>>3]&(1<<(m&7)))) continue;
                int k=m/q, slot=m%q;
                if(k!=prev){node=wrap(node0+360.*k/p);cn=cos(node*rad);sn=sin(node*rad);prev=k;}
                long long z=(1LL*p*slot-1LL*twist*k)%(p*q);if(z<0)z+=p*q;
                double phase=wrap(phase0+360.*z/(p*q)),a=cos(phase*rad),b=sin(phase*rad);
                double x=r*(a*cn-b*sn*ci), y=r*(a*sn+b*cn*ci), zz=r*b*si;
                if(w.at-w.data>int(sizeof(w.data))-1024)w.flush();
                w.integer(++count);w.comma();w.integer(layer);w.comma();w.num(h);w.comma();
                w.integer(k);w.comma();w.integer(slot);w.comma();w.num(node);w.comma();
                w.num(inc);w.comma();w.num(phase);w.comma();w.num(x);w.comma();
                w.num(y);w.comma();w.num(zz);w.comma();w.num(period);w.comma();
                w.add(pat);w.comma();w.integer(m);w.comma();w.integer(p);w.comma();
                w.integer(q);w.comma();w.integer(twist);w.comma();w.add(epoch);*w.at++='\n';
            }
            if(count-prevcount!=n)throw runtime_error("Wrong mark count");
        }
        if(count!=ntotal || !(cin>>ws).eof() || cin.bad())throw runtime_error("Incorrect total or trailing input");
        w.close();
        cout<<count<<"\n";return 0;
    } catch(const exception& err){cerr<<err.what()<<'\n';return 1;}
}
