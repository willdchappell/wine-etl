import pandas as pd

def extract(red_path, white_path):
    rdata = pd.read_csv(red_path, sep=";")
    wdata = pd.read_csv(white_path, sep=";")
    return rdata, wdata
