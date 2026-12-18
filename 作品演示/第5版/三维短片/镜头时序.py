"""片内时刻映射到归档试验时钟；三维场景及字幕共用同一剪辑时序。"""
def lerp(a,b,t):return a+t*(b-a)
def interpolate(knots,x):
    for (t,y),(tt,yy) in zip(knots,knots[1:]):
        if x<tt:return lerp(y,yy,max(0,(x-t)/(tt-t)))
    return knots[-1][1]
def setup(f):
    sec=(f-1)/12
    if sec<3.5:return 'baseline',interpolate(((0,60),(3.5,279)),sec),0,sec/3.5
    if sec<6.75:return 'drop_tpdo',interpolate(((3.5,285),(4.45,300),(5.05,330),(6.75,480)),sec),1,(sec-3.5)/3.25
    if sec<10:return 'drop_rpdo',interpolate(((6.75,285),(7.5,300),(8.66,391),(9.15,400),(10,502)),sec),1,(sec-6.75)/3.25
    if sec<15.5:return 'drop_rpdo',interpolate(((10,510),(10.8,550),(12.1,610),(12.65,620),(13.1,630),(13.55,640),(14,650),(15.5,685)),sec),2,(sec-10)/5.5
    return 'drop_rpdo',interpolate(((15.5,685),(16.05,700),(17.1,740),(20,800)),sec),3,(sec-15.5)/4.5
