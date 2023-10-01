import xarray as xr
from connector import copernicusmarine_datastore
from dotenv import load_dotenv
import os

load_dotenv()

USERNAME = os.getenv("COPERNICUS_USERNAME")
PASSWORD = os.getenv("COPERNICUS_PASSWORD")
DATASET_ID = 'cmems_mod_glo_wav_anfc_0.083deg_PT3H-i'

data_store = copernicusmarine_datastore(DATASET_ID, USERNAME, PASSWORD)
DS = xr.open_dataset(data_store)

print("Done.")
