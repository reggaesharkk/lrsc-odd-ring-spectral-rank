// Independent exclusion traversal for supplied S2 intervals.
// Enumerate increasing omitted-index tuples; each subtree is counted by C(n,k).
// Bounds via direct sorted suffix endpoints, not dynamic programming.
// Full real-space coordinates; no floating-point arithmetic.
#include <algorithm>
#include <array>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>
using I=std::int64_t; using W=__int128_t; using Count=std::uint64_t;
constexpr int N=50,M=99,D=2*M;
using Vec=std::array<I,D>;
struct Atom{Vec lo{},hi{}; int id;};
std::array<Atom,N> a;
I mins[N+1][N+1][D]{},maxs[N+1][N+1][D]{};
Count choose[N+1][N+1]{};
W threshold[2]; Count nodes,covered,prunes[2],survivors;
W parse(const std::string&s){if(s.empty()||s.size()>32)throw std::runtime_error("threshold length");W x=0;for(char c:s){if(c<'0'||c>'9')throw std::runtime_error("threshold digits");x=x*10+c-'0';}if(x<=0||x>W(1000000000000000LL)*1000000000000000LL)throw std::runtime_error("threshold bound");return x;}
W mag(I x){return x<0?-W(x):W(x);}
W score(const Atom& z){W r=0;for(int t=0;t<D;t++){W b=std::max(mag(z.lo[t]),mag(z.hi[t]));r+=b*b;}return r;}
void visit(int start,int k,const Vec& lo,const Vec& hi){
 ++nodes;
 for(int family=0;family<2;family++){
  W sum=0;
  for(int t=family*M;t<(family+1)*M;t++){
   I l=lo[t]+mins[start][k][t],h=hi[t]+maxs[start][k][t];
   if(l>h)throw std::runtime_error("reversed box");
   W x=l>0?W(l):h<0?-W(h):0;sum+=x*x;
   if(sum>threshold[family]){++prunes[family];covered+=choose[N-start][k];return;}
  }
 }
 if(k==0){++survivors;return;}
 // Each child fixes the next omitted channel. All skipped indices are retained.
 for(int i=start;i<=N-k;i++){
  Vec l=lo,h=hi;for(int t=0;t<D;t++){l[t]+=a[i].lo[t];h[t]+=a[i].hi[t];}
  visit(i+1,k-1,l,h);
 }
}
int main(int argc,char**argv){
 if(argc!=2)return 2;
 std::ifstream in(argv[1]);std::string tag,f,o;int n,m,q0,q1;I scale;
 if(!(in>>tag>>n>>m>>scale>>q0>>q1>>f>>o)||tag!="LRSC_S2_BB_V1"||n!=N||m!=M||scale!=1000000000000000LL||q0!=26||q1!=39)throw std::runtime_error("header");
 threshold[0]=parse(f);threshold[1]=parse(o);
 bool seen[N][M]{};
 for(int j=0;j<N*M;j++){int r,t;I fl,fh,ol,oh;if(!(in>>r>>t>>fl>>fh>>ol>>oh)||r<0||r>=N||t<0||t>=M||seen[r][t]||fl>fh||ol>oh)throw std::runtime_error("row");for(I v:{fl,fh,ol,oh})if(mag(v)>2000000000000000LL)throw std::runtime_error("coefficient range");seen[r][t]=true;a[r].id=r;a[r].lo[t]=fl;a[r].hi[t]=fh;a[r].lo[M+t]=ol;a[r].hi[M+t]=oh;}
 if(in>>tag)throw std::runtime_error("trailing input");
 std::sort(a.begin(),a.end(),[](const Atom&x,const Atom&y){W u=score(x),v=score(y);return u==v?x.id<y.id:u>v;});
 for(int s=0;s<=N;s++)for(int t=0;t<D;t++){
  std::vector<I> l,h;for(int j=s;j<N;j++){l.push_back(a[j].lo[t]);h.push_back(a[j].hi[t]);}
  std::sort(l.begin(),l.end());std::sort(h.rbegin(),h.rend());
  for(int k=1;k<=N-s;k++){mins[s][k][t]=mins[s][k-1][t]+l[k-1];maxs[s][k][t]=maxs[s][k-1][t]+h[k-1];}
 }
 for(int n0=0;n0<=N;n0++){choose[n0][0]=choose[n0][n0]=1;for(int k=1;k<n0;k++)choose[n0][k]=choose[n0-1][k-1]+choose[n0-1][k];}
 Count total=0,total_nodes=0;bool pass=true;
 // Extend to q=50, independently excluding K=0..10 too.
 for(int q=26;q<=50;q++){nodes=covered=prunes[0]=prunes[1]=survivors=0;visit(0,q,Vec{},Vec{});bool ok=covered==choose[N][q]&&survivors==0;pass&=ok;total+=covered;total_nodes+=nodes;std::cout<<"q="<<q<<" K="<<N-q<<" nodes="<<nodes<<" field_prunes="<<prunes[0]<<" output_prunes="<<prunes[1]<<" covered="<<covered<<" expected="<<choose[N][q]<<" survivors="<<survivors<<" status="<<(ok?"EXCLUDED":"NOT_EXCLUDED")<<std::endl;}
 std::cout<<"total_covered="<<total<<" total_nodes="<<total_nodes<<" STATUS="<<(pass?"ALL_K_0_TO_24_EXCLUDED":"INCOMPLETE")<<std::endl;return pass?0:1;
}
