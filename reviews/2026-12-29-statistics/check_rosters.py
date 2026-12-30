import numpy as np
from scipy.stats import binomtest
from fish_research.confirmatory.observations import Observations
from fish_research.confirmatory.twoway import one_sided
from fish_research.ss1x.grid import base_settings, settings_for, NULL
from fish_research.ss1.truth import population_truths
s = settings_for(base_settings((1.,.1),informative=.3),NULL)
print("Informative nominal null actual population truths:", population_truths(s,20261229),flush=True)
rng=np.random.default_rng(20261229)
P,G,K,R=29,150,6,3000
# Fixed, deliberately equal-probability matchmaking. No activity--trait association.
roster=np.array([rng.choice(P,K,replace=False) for _ in range(G)])
pl=roster.flatten(); ga=np.repeat(np.arange(G),K)
cnt=np.bincount(pl,minlength=P)
print("Fixed roster counts",cnt, "effective",cnt.sum()**2/(cnt**2).sum(),flush=True)
ds=[1.]*(G*K)
# Own trait Var=.1; game shock Var=.2; independent seat shock Var=.7.
# y_i = own trait + beta*mean(other five traits) + game + noise
# True variance of grand mean: (1+beta)^2 * .1*sum(count^2)/(G*K)^2 + .2/G + .7/(G*K).
for beta in (0.,.5,1.):
    estimates, ses, rej, df, cover = [],[],[],[],[]
    rng=np.random.default_rng(20261230)
    for i in range(R):
        u=rng.normal(0,np.sqrt(.1),P)
        v=rng.normal(0,np.sqrt(.2),G)
        e=rng.normal(0,np.sqrt(.7),G*K)
        scores=(u[roster]+beta*(u[roster].sum(axis=1,keepdims=True)-u[roster])/(K-1)+v[:,None]).ravel()+e
        obs=Observations.of(scores.tolist(),ds,ga.tolist(),pl.tolist())
        res=one_sided(obs,"t",variance="CR2",dof="imbens-kolesar")
        estimates.append(res.estimate);ses.append(res.se);rej.append(res.p<=.05);df.append(res.df);cover.append(res.interval95[0]<=0<=res.interval95[1])
    true_se=np.sqrt((1+beta)**2*.1*(cnt**2).sum()/(G*K)**2+.2/G+.7/(G*K))
    lo,hi=binomtest(sum(rej),R).proportion_ci()
    print(beta,"true SE",true_se,"empirical SD",np.std(estimates,ddof=1),"RMS SE",np.sqrt(np.mean(np.array(ses)**2)),"reject",np.mean(rej),"CI",lo,hi,"median df",np.median(df),"coverage",np.mean(cover),flush=True)
