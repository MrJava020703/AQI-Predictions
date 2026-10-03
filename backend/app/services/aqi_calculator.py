"""US EPA-style breakpoint conversion; concentrations use µg/m³ except CO (ppm)."""
BREAKPOINTS={
 "pm25":[(0,12,0,50),(12.1,35.4,51,100),(35.5,55.4,101,150),(55.5,150.4,151,200),(150.5,250.4,201,300),(250.5,500.4,301,500)],
 "pm10":[(0,54,0,50),(55,154,51,100),(155,254,101,150),(255,354,151,200),(355,424,201,300),(425,604,301,500)],
 "o3":[(0,54,0,50),(55,70,51,100),(71,85,101,150),(86,105,151,200),(106,200,201,300)],
 "co":[(0,4.4,0,50),(4.5,9.4,51,100),(9.5,12.4,101,150),(12.5,15.4,151,200),(15.5,30.4,201,300)],
 "no2":[(0,53,0,50),(54,100,51,100),(101,360,101,150),(361,649,151,200),(650,1249,201,300)],
 "so2":[(0,35,0,50),(36,75,51,100),(76,185,101,150),(186,304,151,200),(305,604,201,300)]}
def sub_index(pollutant, value):
    if value is None: return 0
    for lo,hi,ilo,ihi in BREAKPOINTS[pollutant]:
        if lo <= value <= hi: return round((ihi-ilo)/(hi-lo)*(value-lo)+ilo)
    return 500
def calculate_aqi(pollutants):
    indices={k:sub_index(k,v) for k,v in pollutants.items() if k in BREAKPOINTS}
    dominant=max(indices,key=indices.get) if indices else "pm25"
    return min(500,indices.get(dominant,0)),dominant,indices
def category(aqi):
    return next(label for upper,label in [(50,"Good"),(100,"Moderate"),(150,"Unhealthy for sensitive groups"),(200,"Unhealthy"),(300,"Very unhealthy"),(500,"Hazardous")] if aqi<=upper)
