// Page 12 wide search: for one inclination (degrees, 0<i<90) the best lattice at each of the 75 short-grid heights.
// Largest pq with every chord above 20 km, then largest minimum chord, then least (p,q,f). Prints: level p q f chord_km
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <vector>
int main(int c,char**v){const double inc=atof(v[1])*M_PI/180,ci=cos(inc),R=6378.135;
  std::vector<double> lim(75);for(int l=0;l<75;l++)lim[l]=10/(R+500+1500.*l/74); // chord/2r must exceed this
  int left=74; // heights are filled from the highest (loosest) down
  for(int N=40000;N>=2078&&left>=0;N--){double best=lim[left];int bp=0,bq=0,bf=0;
    for(int p=1;p<=2600&&p<=N;p++){if(N%p)continue;int q=N/p;if(q>2700||(q>1&&sin(M_PI/q)<=lim[left]))continue;
      std::vector<double> amp(p/2+1),ph(p/2+1);for(int k=1;k<=p/2;k++){double b=M_PI*k/p,A=cos(b),B=ci*sin(b);amp[k]=std::hypot(A,B);ph[k]=atan2(B,A)/M_PI*q;}
      double own=q>1?sin(M_PI/q):1;
      for(int f=0;f<p;f++){double d=own;
        for(int k=1;k<=p/2&&d>best;k++){double x=ph[k]-double((long)f*k%((long)p*q))/p;x-=std::round(x);d=std::min(d,amp[k]*std::fabs(sin(M_PI*x/q)));}
        if(d>best*(1+1e-12)){best=d;bp=p;bq=q;bf=f;}}}
    for(;bp&&left>=0&&best>lim[left];left--)printf("%d %d %d %d %.6f\n",left,bp,bq,bf,2*best/lim[left]*10);}
}
