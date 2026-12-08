"""Small geometry trace mapping pixel centers between the source and the view."""
import numpy as np

class GeometryMap:
    def __init__(self, shape):
        self.source_shape=shape
        self.steps=[]

    def matrix(self, inverse):
        inverse=np.asarray(inverse,dtype=np.float64)
        self.steps.append(('matrix',inverse,np.linalg.inv(inverse)))

    def crop(self,left,top):
        self.matrix([[1,0,left],[0,1,top],[0,0,1]])

    def lens(self,width,height,amount):
        if amount:self.steps.append(('lens',width,height,amount*.0035))

    def map(self, point, forward=False):
        x,y=map(float,point)
        for step in (self.steps if forward else reversed(self.steps)):
            if step[0]=='matrix':
                p=step[2 if forward else 1] @ np.array([x,y,1])
                if abs(p[2])<1e-9:return float('nan'),float('nan')
                x,y=p[:2]/p[2]
            else:
                _,w,h,k=step
                a,b=max(1,(w-1)/2),max(1,(h-1)/2)
                nx,ny=(x-(w-1)/2)/a,(y-(h-1)/2)/b
                if forward:
                    # Invert the green-channel radial map on its central branch.
                    target=np.hypot(nx,ny);r=target
                    for _ in range(16):
                        derivative=1+1.5*k*r*r
                        if derivative<=.001:break
                        r=max(0,r-(r*(1+k*r*r/2)-target)/derivative)
                    f=r/target if target>1e-12 else 1
                else:f=1+k*(nx*nx+ny*ny)/2
                x,y=nx*f*a+(w-1)/2,ny*f*b+(h-1)/2
        return float(x),float(y)
