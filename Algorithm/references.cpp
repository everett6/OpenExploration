// Page 12: largest p*q lattice at one height with full-cycle separation above (or at least) 1 degree.
// Usage: references inc pmax qmax pqmax ; prints maxima for >= and > with the least (p,q,f)
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <vector>
#include <algorithm>
int main(int c,char**v){double inc=atof(v[1])*M_PI/180,ci=cos(inc),lim=sin(M_PI/360);int pm=atoi(v[2]),qm=atoi(v[3]),cap=atoi(v[4]);
  for(int strict=0;strict<2;strict++){std::vector<std::pair<int,int>> L;
    for(int p=1;p<=pm;p++)for(int q=1;q<=qm&&(long)p*q<=cap;q++)L.push_back({p,q});
    std::stable_sort(L.begin(),L.end(),[](auto a,auto b){return a.first*a.second>b.first*b.second;});
    for(auto [p,q]:L){ if(q>1&&(strict?sin(M_PI/q)<=lim+1e-12:sin(M_PI/q)<lim-1e-12))continue;
      int found=-1;
      #pragma omp parallel for schedule(dynamic,8) reduction(max:found)
      for(int f=0;f<p;f++){bool ok=true;
        for(int k=1;k<=p/2&&ok;k++){double b=M_PI*k/p,A=cos(b),B=ci*sin(b),amp=std::hypot(A,B),ph=atan2(B,A); // chord/2r = amp|sin(c+ph)|
          double x=(ph/M_PI-double(f)*k/(double(p)*q))*q; x-=std::round(x); // nearest slot
          double d=amp*std::fabs(sin(M_PI*x/q)); if(strict?d<=lim+1e-12:d<lim-1e-12)ok=false;}
        if(ok)found=std::max(found,p-f);}
      if(found>0){printf("%s %s: %d = %d x %d f=%d\n",v[1],strict?"> 1":">=1",p*q,p,q,p-found);break;}}}}
