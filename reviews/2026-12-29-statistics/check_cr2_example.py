import numpy as np
from math import comb
p=np.array([0,0,1,1]);g=np.array([0,1,0,1]);n=4
Q=np.zeros((n,n))
for labs,sign in [(p,1),(g,1),(np.arange(n),-1)]:
    for j in np.unique(labs):
        a=(labs==j).astype(float); q=a.mean(); m=a-q
        Q+=sign/(1-q)*np.outer(m,m)
O=.5*np.eye(n)+.5*(p[:,None]==p[None,:])
print('eig',np.linalg.eigvalsh(Q),'expected',np.trace(Q@O)/n**2,'variance',O.sum()/n**2)
print('random rosters share >=1',1-comb(23,6)/comb(29,6))
