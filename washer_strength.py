# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy", "scipy"]
# ///
"""軸対称のカップ座面・摩擦なし接触の静的比較。長さ mm、力 N。"""
import numpy as np
from scipy import sparse
from scipy.spatial import cKDTree
from scipy.sparse.linalg import spsolve


def solve(kind, step=.05, thickness=1.4, rubber=30., force=125., radius=5., fillet=0.):
    # Q4 axisymmetric elements, strain order r,z,theta,rz (engineering shear).
    points, cells, materials = [], [], []

    def grid(a, b):
        return np.linspace(a, b, round((b-a)/step)+1)

    def body(a, b, z0, z1, E, nu, pocket=None):
        coords = np.array(np.meshgrid(grid(a, b), grid(z0, z1))).reshape(2, -1).T
        idx = np.arange(len(coords)).reshape(-1, len(grid(a,b)))
        faces = np.stack([idx[:-1,:-1],idx[:-1,1:],idx[1:,1:],idx[1:,:-1]],-1).reshape(-1,4)
        if pocket:
            r, z = coords[faces].mean(axis=1).T
            faces = faces[(r > pocket) | (z < thickness)]
        if pocket and fillet:
            # 円弧を要素中心で判定する階段近似。
            r, z = coords[faces].mean(axis=1).T
            dr = np.maximum(r - b + fillet, 0)
            dz = np.maximum(z - z1 + fillet, 0)
            faces = faces[dr**2 + dz**2 <= fillet**2]
        used, ids = np.unique(faces.ravel(),return_inverse=True)
        cells.extend(ids.reshape(-1,4)+len(points))
        points.extend(coords[used])
        materials.extend([(E,nu)]*len(faces))
        return {(round(r,5),round(z,5)):i for i,(r,z) in
                enumerate(coords[used],len(points)-len(used))}

    steel, tpr = kind == 'SPWF3', kind == 'EA949ZB-33'
    cup = body(1.7,radius,0,thickness+(3.8 if steel else 3.3),2050,.35,3.7 if steel else 3.1)
    nc = len(cells)
    top = bottom = cup
    if steel:
        top = body(1.6,3.5,thickness,thickness+.5,193000,.30)
    if tpr:
        bottom = body(1.6,4.5,-.8,0,rubber,.45)
    p, el = np.array(points),np.array(cells)
    E, nu = np.array(materials).T
    mu = E/(2*(1+nu))
    D = (2*mu[:,None,None])*np.diag([1,1,1,.5])
    D[:,:3,:3] += (2*mu*nu/(1-2*nu))[:,None,None]
    mid = p[el].mean(axis=1)
    u, v = np.array([[-1,1,1,-1],[-1,-1,1,1]])
    def strain(x,y):
        N = (1+x*u)*(1+y*v)/4
        r = mid[:,0]+x*step/2
        B = np.zeros((len(el),4,8))
        B[:,0,::2] = B[:,3,1::2] = u*(1+y*v)/(2*step)
        B[:,1,1::2] = B[:,3,::2] = v*(1+x*u)/(2*step)
        B[:,2,::2] = N/r[:,None]
        return B, 2*np.pi*r*step**2
    k = np.zeros((len(el),8,8))
    for x in [-1,1]:
        for y in [-1,1]:
            B, vol = strain(x/np.sqrt(3),y/np.sqrt(3))
            k += (B.transpose(0,2,1)@D@B)*(vol/4)[:,None,None]
    dof = (2*el[:,:,None]+np.arange(2)).reshape(-1,8)
    rows,cols = np.broadcast_arrays(dof[:,:,None],dof[:,None,:])
    K = sparse.coo_matrix((k.ravel(),(rows.ravel(),cols.ravel()))).tocsc()
    def line(mesh,a,b,z):
        return np.array([2*mesh[round(r,5),round(z,5)]+1 for r in grid(a,b)])
    # C d <= 0: bolt, shaft, and contact between separate parts.
    head = line(top,1.6 if steel else 1.7,2.75,thickness+(.5 if steel else 0))
    shaft = line(bottom,1.6 if tpr else 1.7,3,-.8 if tpr else 0)
    eye = sparse.eye(K.shape[0],format='csr')
    constraints = [eye[head],-eye[shaft]]
    if steel:
        constraints.append(eye[line(cup,1.7,3.5,thickness)]-eye[line(top,1.7,3.5,thickness)])
    if tpr:
        constraints.append(eye[line(bottom,1.7,4.5,0)]-eye[line(cup,1.7,4.5,0)])
    C = sparse.vstack(constraints,format='csr')
    load = line(bottom,3.3,4.5 if tpr else radius,-.8 if tpr else 0)
    F = np.zeros(K.shape[0])
    F[load] = p[load//2,0]
    F[load[[0,-1]]] *= .5
    F *= force/F.sum()
    active = np.ones(C.shape[0],bool)
    for _ in range(80):
        A = C[active]
        system = sparse.bmat([[K,A.T],[A,None]],format='csc')
        sol = spsolve(system,np.r_[F,np.zeros(A.shape[0])])
        d = sol[:len(F)]
        reactions = np.zeros(len(active))
        reactions[active] = sol[len(F):]
        new = np.where(active,reactions>=-1e-8,C@d>1e-9)
        if np.array_equal(active,new):
            break
        active = new
    else:
        raise RuntimeError('contact not converged')
    assert abs(reactions[:len(head)].sum()-reactions[len(head):len(head)+len(shaft)].sum()-force)<1e-5
    B,vol = strain(0,0)
    eps = (B@d[dof,None])[:,:,0]
    r,z,h,t = (D@eps[:,:,None])[:,:,0].T
    vm = np.sqrt(((r-z)**2+(z-h)**2+(h-r)**2)/2+3*t*t)
    # Local volume average on a 0.2 mm radius to reduce corner sensitivity.
    tree = cKDTree(mid[:nc])
    M = tree.sparse_distance_matrix(tree,.200001,output_type='coo_matrix')
    M.data[:] = 1
    avg = (M@(vm[:nc]*vol[:nc]))/(M@vol[:nc])
    # 50 g at 0.5 m/s: twice the kinetic energy is 12.5 N mm.
    peak = np.sqrt(12.5 * force**2 / (F@d))
    print("elastic impact N, MPa", round(peak,1), round(avg.max()*peak/force,1))
    print(kind,step,thickness,rubber,'VM avg',round(avg.max(),2),'at',mid[avg.argmax()],
          'work-equivalent displacement',round(F@d/force,5),
          'added peak axial strain',round(abs(eps[nc:,1]).max(),3) if tpr else '-')


if __name__ == '__main__':
    print("EA949ZB-33, OD 9 mm R0.6")
    solve("EA949ZB-33", step=.025, radius=4.5, fillet=.6)
    print("Original OD 10 mm comparison")
    for kind in ['cup','SPWF3','EA949ZB-33']:
        for step in [.05,.025]:
            solve(kind,step)
        solve(kind,thickness=2.5)
    for modulus in [10.,100.]:
        solve('EA949ZB-33',rubber=modulus)
