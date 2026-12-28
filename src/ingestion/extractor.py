from pathlib import Path
import pandas as pd

class CsvExtractor:
    def __init__(self,chunk_size=2000):
        if chunk_size <= 0:
            raise ValueError("The chunk size must be positive integer or > 0")
        self.chunk_size = chunk_size
    def extract(self,file_path):
        file_path = Path(file_path)
        if file_path.is_file() == True:
            reader = pd.read_csv( f"{file_path}",chunksize=self.chunk_size, dtype=str, keep_default_na=False)
            for item in reader:
                yield item
        else: 
            raise FileNotFoundError(f"File is not found {file_path}")



