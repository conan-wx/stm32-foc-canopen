// mm. X: shaft axis. Export flat parts, or preview the assembly.
part="assembly"; $fn=72;
module softrect(w,d,r=3){offset(r=r)square([w-2*r,d-2*r],center=true);}
module slot(l,d){hull()for(x=[-(l-d)/2,(l-d)/2])translate([x,0])circle(d=d);}
module base2(){difference(){softrect(230,150,8);
 for(x=[-102,102],y=[-62,62])translate([x,y])circle(d=5.5);
 // Bracket foot and transparent guard foot, hole centres from base centre
 for(x=[-52,-36],y=[-18,18])translate([x,y])circle(d=4.5);
 for(x=[-23,30],y=[-32,32])translate([x,y])circle(d=4.5);
 for(x=[61,91],y=[-18,18])translate([x,y])slot(12,3.5);
}}
module face2(){difference(){translate([0,32])softrect(58,64,3);translate([0,35])circle(d=25.5);
 for(a=[45:90:315])translate([18*cos(a),35+18*sin(a)])circle(d=4.4);}}
module foot2(){difference(){softrect(28,58,2);for(x=[-8,8],y=[-18,18])translate([x,y])circle(d=4.5);}}
module flange(){// face plane x=-30, motor behind it, axis z=39
 translate([-30,0,4])multmatrix([[0,0,1,0],[1,0,0,0],[0,1,0,0],[0,0,0,1]])linear_extrude(4)face2();
 translate([-44,0,4])linear_extrude(4)foot2();
}
module carrier2(){difference(){softrect(50,50,3);for(x=[-15,15],y=[-18,18])translate([x,y])circle(d=3.5);
 for(y=[-12,12],x=[-20,20]) translate([x,y])rotate(90)slot(9,2.2);}}
module guard(){difference(){
 translate([-24,-34,4])cube([64,68,70]);
 translate([-24.05,-31,3.9])cube([61.05,62,67.1]);
 } // U enclosure closed at shaft end; open back mate to bracket + guard back closure panel
}
module assembled(){
 color("slategray")linear_extrude(4)base2();color("silver")flange();
 color("gray")translate([-71,-21,18])cube([41,42,42]);
 color("silver")translate([-30,0,39])rotate([0,90,0])cylinder(d=5,h=22);
 color([0.1,0.6,0.8,0.25])guard();
 color("silver")translate([76,0,12])linear_extrude(3)carrier2();
 color("seagreen")translate([76-20.5,-15,18])cube([41,30,2]);
}
if(part=="assembly")assembled();else if(part=="base2d")base2();else if(part=="face2d")face2();
else if(part=="foot2d")foot2();else if(part=="carrier2d")carrier2();else if(part=="guard")guard();
