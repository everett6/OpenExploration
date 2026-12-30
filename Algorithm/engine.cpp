// Continuous contact tests (pages 07, 08). Distances km, times s. Build: g++ -O3 -march=native -shared -fPIC
#include <cmath>
#include <vector>
#include <algorithm>
#include <cstdint>
// Regional contact times come from the original code, in integer microseconds: project.hpp once per width, project.cpp linked beside.
#define DIAMETER 5
#define additions add5
#include "original/project.hpp"
#undef DIAMETER
#undef additions
#define DIAMETER 10
#define additions add10
#include "original/project.hpp"
#undef DIAMETER
#undef additions
#define DIAMETER 20
#define additions add20
#include "original/project.hpp"
#undef DIAMETER
#undef additions
#define DIAMETER 50
#define additions add50
#include "original/project.hpp"
#undef DIAMETER
#undef additions
extern "C" int project(int64_t,const double*,const double*,double,double,double,double,int64_t*,int,int);
using std::vector;
static const double R=6378.135, MU=398600.8, SID=86164.0, TAU=2*M_PI;
static double H=259200, AGE=1850.0/RISE, TEND=H+AGE, LOW=155, SPIN=TAU/SID; // regional clock; clock_() switches to the short grid
struct V3{double x,y,z;};
static inline V3 operator-(V3 a,V3 b){return{a.x-b.x,a.y-b.y,a.z-b.z};}
static inline double dot(V3 a,V3 b){return a.x*b.x+a.y*b.y+a.z*b.z;}

struct Mark{ // circular orbit
  double r,n,u0; V3 a,m;
  Mark(double h,double inc,double Om,double u):r(R+h),n(std::sqrt(MU/((R+h)*(R+h)*(R+h)))),u0(u){
    double cO=cos(Om),sO=sin(Om),ci=cos(inc),si=sin(inc); a={cO,sO,0}; m={-sO*ci,cO*ci,si};}
  V3 pos(double t)const{double u=u0+n*t,c=r*cos(u),s=r*sin(u);return{c*a.x+s*m.x,c*a.y+s*m.y,s*m.z};}
  V3 vel(double t)const{double u=u0+n*t,c=r*n*cos(u),s=-r*n*sin(u);return{s*a.x+c*m.x,s*a.y+c*m.y,c*m.z};}
};
struct Herm{ // one segment, X rows are x y z vx vy vz
  const double*A,*B; double t0,dt;
  V3 pos(double t)const{double u=(t-t0)/dt,u2=u*u,u3=u2*u,a=2*u3-3*u2+1,b=(u3-2*u2+u)*dt,c=3*u2-2*u3,d=(u3-u2)*dt;
    return{a*A[0]+b*A[3]+c*B[0]+d*B[3],a*A[1]+b*A[4]+c*B[1]+d*B[4],a*A[2]+b*A[5]+c*B[2]+d*B[5]};}
};
template<class F> static double argmin(F f,double a,double b,int n){ // sample, then golden section
  int k=0;double best=INFINITY;for(int i=0;i<=n;i++){double v=f(a+(b-a)*i/n);if(v<best){best=v;k=i;}}
  double lo=a+(b-a)*std::max(0,k-1)/n,hi=a+(b-a)*std::min(n,k+1)/n;const double g=0.6180339887498949;
  double x1=hi-g*(hi-lo),x2=lo+g*(hi-lo),f1=f(x1),f2=f(x2);
  for(int i=0;i<44;i++){if(f1<=f2){hi=x2;x2=x1;f2=f1;x1=hi-g*(hi-lo);f1=f(x1);}else{lo=x1;x1=x2;f1=f2;x2=lo+g*(hi-lo);f2=f(x2);}}
  double x=f1<=f2?x1:x2,e=a+(b-a)*k/n;return f(x)<=best?x:e;}
template<class F> static double edge(F f,double in,double out){ // f(in)<=0<f(out)
  for(int i=0;i<60;i++){double m=.5*(in+out);(f(m)<=0?in:out)=m;}return in;}

struct Site{double cp,sp,L0;V3 e(double t)const{double L=L0+SPIN*t;return{cp*cos(L),cp*sin(L),sp};}};
struct Hit{int32_t id,site,dir,ic;double lo,hi;};

// Blocked departures for every limit c while the object stays in [ta,tb]
template<class P> static void crossing(const P&p,double ta,double tb,const Site&s,int is,int id,const double*cs,int nc,vector<Hit>&out,int n=8){
  ta=std::max(ta,0.);tb=std::min(tb,TEND);if(ta>=tb)return;
  auto rho2=[&](double t){V3 x=p.pos(t);double h=dot(x,s.e(t));return h<=0?INFINITY:dot(x,x)-h*h;};
  double tm=argmin(rho2,ta,tb,n),q=rho2(tm);
  for(int ic=0;ic<nc;ic++){double c=cs[ic];if(q>c*c)continue;
    auto g=[&](double t){return rho2(t)-c*c;};
    double t1=g(ta)<=0?ta:edge(g,tm,ta),t2=g(tb)<=0?tb:edge(g,tm,tb);
    for(int dir=0;dir<2;dir++){ // 0 inward, 1 outward
      auto lim=[&](double t,double&lo,double&hi){V3 x=p.pos(t);double h=dot(x,s.e(t)),w=(1/RISE)*std::sqrt(std::max(0.,c*c-(dot(x,x)-h*h)));
        double a=dir?(h-R-LOW)/RISE:(2005-h+R)/RISE;lo=std::max(0.,a-w);hi=std::min(AGE,a+w);return lo<=hi;};
      auto f1=[&](double t){double l,h;return lim(t,l,h)?t-h:INFINITY;};
      auto f2=[&](double t){double l,h;return lim(t,l,h)?l-t:INFINITY;};
      double lo=f1(argmin(f1,t1,t2,24)),hi=-f2(argmin(f2,t1,t2,24));
      if(!std::isfinite(lo)||!std::isfinite(hi))continue;
      lo=std::max(lo,0.);hi=std::min(hi,H);if(lo<=hi)out.push_back({id,is,dir,ic,lo,hi});}}}

static inline void amin(double*p,double v){double o;__atomic_load(p,&o,__ATOMIC_RELAXED);
  while(v<o&&!__atomic_compare_exchange(p,&o,&v,true,__ATOMIC_RELAXED,__ATOMIC_RELAXED));}

// Calls fn(plane) for planes whose normal is within asin(s) of perpendicular to unit x
template<class F> static void planes(V3 x,double inc,int p,double s,F fn){
  double cd=std::hypot(x.x,x.y),al=atan2(x.y,x.x),k=sin(inc)*cd,z=cos(inc)*x.z;
  if(k<1e-12){if(std::fabs(z)<=s)for(int i=0;i<p;i++)fn(i);return;}
  double lo=(-s-z)/k,hi=(s-z)/k;if(lo>1||hi<-1)return;lo=asin(std::max(lo,-1.));hi=asin(std::min(hi,1.));
  auto run=[&](double a,double b){long i=ceil((al+a)*p/TAU-1e-9),j=floor((al+b)*p/TAU+1e-9);if(j-i>=p)j=i+p-1;for(;i<=j;i++)fn(int(((i%p)+p)%p));};
  if(M_PI-hi<=hi)run(lo,M_PI-lo);else{run(lo,hi);run(M_PI-hi,M_PI-lo);}}

extern "C"{
void clock_(double h,double age,double low,double spin){H=h;AGE=age;TEND=h+age;LOW=low;SPIN=spin;}
// First time each mark comes within lim of any object. X[nobj][nt][6], menu m: h,inc_deg,p,q,f ; off = first mark index
void screen(const double*X,int nobj,int nt,double dt,double lim,const double*mm,const int64_t*off,int nm,double*first){
  for(int o=0;o<nobj;o++)for(int s=0;s+1<nt;s++){
    const double*A=X+(size_t(o)*nt+s)*6,*B=A+6;double t0=s*dt,tm=t0+dt/2;
    double ra=std::sqrt(A[0]*A[0]+A[1]*A[1]+A[2]*A[2]);if(!(ra<R+2400))continue; // also skips NaN
    Herm hs{A,B,t0,dt};V3 x=hs.pos(tm);double r=std::sqrt(dot(x,x));
    double rb=std::sqrt(B[0]*B[0]+B[1]*B[1]+B[2]*B[2]);
    double r1=std::min({ra,r,rb})-lim-.5,r2=std::max({ra,r,rb})+lim+.5;
    int g; // menu is sorted by height
    {int a=0,b=nm;while(a<b){int c=(a+b)/2;if(mm[c*5]<r1-R)a=c+1;else b=c;}g=a;}
    if(g>=nm||mm[g*5]>r2-R)continue;
    V3 v={(B[0]-A[0])/dt,(B[1]-A[1])/dt,(B[2]-A[2])/dt};double sp=std::sqrt(dot(v,v))*1.01;
    V3 xh={x.x/r,x.y/r,x.z/r};
    for(;g<nm&&mm[g*5]<=r2-R;g++){const double*q=mm+g*5;double h=q[0],inc=q[1]*M_PI/180,rl=R+h,n=std::sqrt(MU/(rl*rl*rl));
      int P=q[2],Q=q[3];long f=q[4];double sr=(lim+1+dt/2*(sp+rl*n))/std::min(r,rl),ci=cos(inc),si=sin(inc);
      planes(xh,inc,P,sr,[&](int k){double Om=TAU*k/P,cO=cos(Om),sO=sin(Om);
        double us=atan2((-sO*xh.x+cO*xh.y)*ci+si*xh.z,cO*xh.x+sO*xh.y);
        double fr=double((f*k)%P)/P,y=(us-n*tm)*Q/TAU+fr,w=sr*1.02*Q/TAU; // slot index near the object
        // f*k/P whole turns of slot: j - f k/P, keep integer part because it only relabels j
        long whole=(f*k)/P;
        for(long jj=ceil(y-w);jj<=floor(y+w);jj++){long j=(((jj+whole)%Q)+Q)%Q;double*slot=first+off[g]+int64_t(k)*Q+j;
          if(*slot<=t0)continue;
          Mark mk(h,inc,Om,TAU*(double(j)/Q-double(f*k)/(double(P)*Q)));
          V3 d=x-mk.pos(tm),W=v-mk.vel(tm);double ww=dot(W,W),tc=ww>0?std::clamp(-dot(d,W)/ww,-dt/2,dt/2):0;
          V3 e={d.x+W.x*tc,d.y+W.y*tc,d.z+W.z*tc};if(dot(e,e)>(lim+1)*(lim+1))continue;
          auto g2=[&](double t){V3 z=hs.pos(t)-mk.pos(t);return dot(z,z)-lim*lim;};
          double t=argmin(g2,t0,t0+dt,10);if(g2(t)>0)continue;
          amin(slot,g2(t0)<=0?t0:edge(g2,t,t0));}});}}}

// Historical objects against the moving site lines
int64_t back(const double*X,const int*ids,int nobj,int nt,double dt,const double*sites,int ns,const double*cs,int nc,Hit*out,int64_t cap){
  vector<Hit> v;vector<V3> e(size_t(nt)*ns);vector<Site> S(ns);double cm=cs[nc-1];
  for(int i=0;i<ns;i++){S[i]={cos(sites[i*3]),sin(sites[i*3]),sites[i*3+1]+sites[i*3+2]};for(int s=0;s<nt;s++)e[size_t(s)*ns+i]=S[i].e((s+.5)*dt);}
  for(int o=0;o<nobj;o++)for(int s=0;s+1<nt;s++){const double*A=X+(size_t(o)*nt+s)*6,*B=A+6;
    double r2=A[0]*A[0]+A[1]*A[1]+A[2]*A[2];if(!(r2<(R+2005+cm+120)*(R+2005+cm+120)))continue;
    Herm hs{A,B,s*dt,dt};V3 x=hs.pos((s+.5)*dt);double r=std::sqrt(dot(x,x)),m=cm+1+dt/2*12,cut=std::sqrt(std::max(0.,r*r-m*m));
    for(int i=0;i<ns;i++)if(dot(x,e[size_t(s)*ns+i])>=cut)crossing(hs,s*dt,(s+1)*dt,S[i],i,ids[o],cs,nc,v);}
  int64_t n=v.size();std::copy_n(v.begin(),std::min(n,cap),out);return n;}

// The same at the four regional diameters with the original interval arithmetic. ic 0-3 = outer (never too short), 4-7 = inner (never too long)
int64_t catalog(const double*X,const int*ids,int nobj,int nt,const double*deg,double gmst,int ns,Hit*out,int64_t cap){
  static const int DS[4]={5,10,20,50};const double dt=10,cm=25.01,m=cm+1+dt/2*12;vector<Hit> v;vector<V3> e(size_t(nt)*ns);
  for(int i=0;i<ns;i++){double la=deg[2*i]*M_PI/180;Site S{cos(la),sin(la),deg[2*i+1]*M_PI/180+gmst};for(int s=0;s<nt;s++)e[size_t(s)*ns+i]=S.e((s+.5)*dt);}
  int64_t raw[4096];
  for(int o=0;o<nobj;o++)for(int s=0;s+1<nt;s++){const double*A=X+(size_t(o)*nt+s)*6,*B=A+6;
    double r2=A[0]*A[0]+A[1]*A[1]+A[2]*A[2];if(!(r2<(R+2005+cm+120)*(R+2005+cm+120)))continue;
    Herm hs{A,B,s*dt,dt};V3 x=hs.pos((s+.5)*dt);double r=std::sqrt(dot(x,x)),cut=std::sqrt(std::max(0.,r*r-m*m));
    for(int i=0;i<ns;i++)if(dot(x,e[size_t(s)*ns+i])>=cut)for(int c=0;c<4;c++){
      int k=project(s*10,A,B,deg[2*i],deg[2*i+1],gmst,SPIN,raw,1024,DS[c]);if(k<0)return -1;
      for(int j=0;j<k;j++)v.push_back({ids[o],i,int(1-raw[4*j]),int(c+4*raw[4*j+1]),raw[4*j+2]/1e6,raw[4*j+3]/1e6});}}
  int64_t n=v.size();std::copy_n(v.begin(),std::min(n,cap),out);return n;}

// Proposed marks of one menu entry against the site lines, ic as in catalog(); ok[] marks which are eligible
int64_t marks(const double*q,int64_t base,const uint8_t*ok,const double*sites,int ns,Hit*out,int64_t cap){
  vector<Hit> v;double h=q[0],inc=q[1]*M_PI/180,rl=R+h,n=std::sqrt(MU/(rl*rl*rl)),cm=30.02,sg=(cm*1.001)/rl;int P=q[2],Q=q[3];long f=q[4];
  double om=TAU/SID;
  for(int k=0;k<P;k++){double Om=TAU*k/P,cO=cos(Om),sO=sin(Om),ci=cos(inc),si=sin(inc);
    for(int i=0;i<ns;i++){double cp=cos(sites[i*3]),sp=sin(sites[i*3]),L0=sites[i*3+1]+sites[i*3+2];Site S{cp,sp,L0};
      double A=si*cp,z=ci*sp,lo=(-sg-z)/A,hi=(sg-z)/A;if(lo>1||hi<-1)continue;lo=asin(std::max(lo,-1.));hi=asin(std::min(hi,1.));
      auto win=[&](double a,double b){ // Omega-L in [a,b]
        double t0=std::fmod(Om-b-L0,TAU);if(t0<0)t0+=TAU;t0/=om;double len=(b-a)/om;
        for(double ta=t0-SID;ta<=TEND;ta+=SID){double u=std::max(0.,ta-1),w=std::min(TEND,ta+len+1);if(u>=w)continue;
          auto y=[&](double t){V3 e=S.e(t);double us=atan2((-sO*e.x+cO*e.y)*ci+si*e.z,cO*e.x+sO*e.y);return (us-n*t)*Q/TAU;}; // = j - fk/P mod Q
          double y1=y(u),y2=y(w),rate=n*Q/TAU; // unwrap the end with the known mean motion
          double guess=y1-rate*(w-u);y2+=Q*std::round((guess-y2)/Q);
          double pad=sg*1.5*Q/TAU,fk=double(f*k)/P;
          for(long jj=ceil(std::min(y1,y2)-pad+fk);jj<=floor(std::max(y1,y2)+pad+fk);jj++){long j=((jj%Q)+Q)%Q;int64_t id=int64_t(k)*Q+j;if(!ok[id])continue;
            double target=jj-fk,t=.5*(u+w);
            for(int it=0;it<6;it++){double yy=y(t);yy+=Q*std::round((target-yy)/Q);if(it==0)yy=y1+(yy-y1),yy+=Q*std::round((y1-rate*(t-u)-yy)/Q);t+=(yy-target)/rate;}
            double lo=std::max(t-15,0.),hi=std::min(t+15,TEND);if(lo>hi)continue;                 // widest band project.hpp accepts
            double u0=std::fmod(TAU*(double(j)/Q-double(f*k)/(double(P)*Q)),TAU),la=sites[i*3];int c=0;
            auto put=[&](bool in,bool inner,int64_t a,int64_t b){v.push_back({int(base+id),i,in?0:1,c+4*inner,a/1e6,b/1e6});};
            add5::project(rl,inc,Om,u0,n,la,L0,om,lo,hi,put);c=1;add10::project(rl,inc,Om,u0,n,la,L0,om,lo,hi,put);
            c=2;add20::project(rl,inc,Om,u0,n,la,L0,om,lo,hi,put);c=3;add50::project(rl,inc,Om,u0,n,la,L0,om,lo,hi,put);}}};
      if(M_PI-hi<=hi)win(lo,M_PI-lo);else{win(lo,hi);win(M_PI-hi,M_PI-lo);}}}
  int64_t N=v.size();std::copy_n(v.begin(),std::min(N,cap),out);return N;}

// The same for lines fixed in inertial space (SPIN=0): every pass of an eligible mark over each line
int64_t fixed(const double*q,int64_t base,const uint8_t*ok,const double*sites,int ns,const double*cs,int nc,Hit*out,int64_t cap){
  vector<Hit> v;double h=q[0],inc=q[1]*M_PI/180,rl=R+h,n=std::sqrt(MU/(rl*rl*rl)),cm=cs[nc-1],ci=cos(inc),si=sin(inc);int P=q[2],Q=q[3];long f=q[4];
  for(int i=0;i<ns;i++){Site S{cos(sites[i*3]),sin(sites[i*3]),sites[i*3+1]+sites[i*3+2]};V3 e=S.e(0);
    planes(e,inc,P,cm*1.001/rl,[&](int k){double Om=TAU*k/P,cO=cos(Om),sO=sin(Om),us=atan2((-sO*e.x+cO*e.y)*ci+si*e.z,cO*e.x+sO*e.y),half=2+cm/(rl*n*.8);
      for(int j=0;j<Q;j++){int64_t id=int64_t(k)*Q+j;if(!ok[id])continue;double u0=TAU*(double(j)/Q-double(f*k)/(double(P)*Q));
        double t=std::fmod(us-u0,TAU);if(t<0)t+=TAU;t=t/n-TAU/n;Mark mk(h,inc,Om,u0);
        for(;t<=TEND+half;t+=TAU/n)if(t>=-half)crossing(mk,t-half,t+half,S,i,int(base+id),cs,nc,v,12);}});}
  int64_t N=v.size();std::copy_n(v.begin(),std::min(N,cap),out);return N;}

// Direct probe used by the tests: distance vehicle-to-mark
double probe(const double*q,int k,int j,const double*site,int dir,double d,double a){
  int P=q[2],Q=q[3];Mark mk(q[0],q[1]*M_PI/180,TAU*k/P,TAU*(double(j)/Q-q[4]*k/(double(P)*Q)));Site S{cos(site[0]),sin(site[0]),site[1]+site[2]};
  double t=d+a,r=R+(dir?LOW+RISE*a:2005-RISE*a);V3 e=S.e(t),x=mk.pos(t),z={x.x-r*e.x,x.y-r*e.y,x.z-r*e.z};return std::sqrt(dot(z,z));}
}
