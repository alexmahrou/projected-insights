import json,csv,pathlib,datetime as dt,numpy as np
from scipy.io import netcdf_file
T=pathlib.Path('/tmp/anchor'); d=json.loads((T/'rain.json').read_text()); out=T/'rain_inputs';out.mkdir(exist_ok=True)
r=np.array([f['grid'] for f in d['frames']],dtype='float64').reshape(-1,3,3)
start=dt.datetime.fromisoformat(d['frames'][0]['utc'].replace('Z','+00:00')); seconds=np.array([(dt.datetime.fromisoformat(f['utc'].replace('Z','+00:00'))-start).total_seconds() for f in d['frames']],dtype='int32')
assert np.all(np.diff(seconds)==120) and len(seconds)==61
with netcdf_file(out/'MRMS_2min_accumulation_UTC.nc','w',version=2) as f:
 f.Conventions='CF-1.8';f.title='June 25 2025 Denver MRMS radar-only 2-min rain depth, source rate held forward';f.source=d['archive'];f.history='Archived rates held forward 120s as original benchmark; not gauge-calibrated precipitation nor forecast'
 for k,n in [('time',len(seconds)),('lat',3),('lon',3),('nv',2)]:f.createDimension(k,n)
 t=f.createVariable('time','i',('time',));t[:]=seconds+120;t.units='seconds since 2025-06-26 01:00:00 UTC';t.calendar='standard';t.standard_name='time';t.bounds='time_bounds'
 tb=f.createVariable('time_bounds','i',('time','nv'));tb[:]=np.column_stack((seconds,seconds+120));tb.units=t.units
 lat=f.createVariable('lat','d',('lat',));lat[:]=d['grid']['lat'];lat.units='degrees_north';lat.standard_name='latitude';lat.axis='Y';lat.bounds='lat_bounds'
 lon=f.createVariable('lon','d',('lon',));lon[:]=d['grid']['lon'];lon.units='degrees_east';lon.standard_name='longitude';lon.axis='X';lon.bounds='lon_bounds'
 lb=f.createVariable('lat_bounds','d',('lat','nv'));lb[:]=np.column_stack((lat[:]+.005,lat[: ]-.005)); ob=f.createVariable('lon_bounds','d',('lon','nv'));ob[:]=np.column_stack((lon[: ]-.005,lon[: ]+.005))
 p=f.createVariable('precipitation_amount','f',('time','lat','lon'));p[:]=r/30;p.units='mm';p.long_name='precipitation depth during preceding 120 seconds';p.standard_name='lwe_thickness_of_precipitation_amount';p.cell_methods='time: sum'
 rate=f.createVariable('radar_precipitation_rate','f',('time','lat','lon'));rate[:]=r;rate.units='mm h-1';rate.long_name='MRMS instantaneous radar-only rate at interval start'
with open(out/'MRMS_2min_9pixels.csv','w',newline='') as f:
 w=csv.writer(f);w.writerow(['time_start_UTC','time_end_UTC','lon_deg','lat_deg','original_rate_mm_per_h','interval_mm','interval_inches'])
 for i,frame in enumerate(d['frames']):
  for y,lat in enumerate(d['grid']['lat']):
   for x,lon in enumerate(d['grid']['lon']):
    a=r[i,y,x];w.writerow([frame['utc'],(start+dt.timedelta(seconds=int(seconds[i])+120)).isoformat(),lon,lat,a,a/30,a/30/25.4])
with netcdf_file(out/'MRMS_2min_accumulation_UTC.nc','r',mmap=False) as f: assert np.allclose(f.variables['precipitation_amount'][:],r/30,atol=1e-6)
report={'frames':len(r),'interval_seconds':120,'begin_utc':d['frames'][0]['utc'],'end_utc':(start+dt.timedelta(seconds=int(seconds[-1])+120)).isoformat(),'full_event_depth_mm_grid_north_to_south':np.round(r.sum(axis=0)/30,6).tolist(),'native_precip_units':'mm per interval','US_customary_conversion':'divide mm by 25.4 -> inches','rain_QPE_is_observed_historical_not_future_forecast':True,'source_archive':d['archive'],'hourly_independent_check_mm':d['hourlyPass2Mm']};(out/'rain_manifest.json').write_text(json.dumps(report,indent=2));print(report)
