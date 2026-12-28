import logging 
logger = logging.getLogger(__name__)

class DataValidator:
    def __init__(self, required_columns, key_column=None):
        required_columns = set(required_columns)
        if len(required_columns) <= 0:
            raise ValueError("The number of column should be >= 1")
        self.required_columns = required_columns
        if key_column is not None and key_column not in required_columns:
            raise ValueError("Key column you assigned is not on the required column")
        self.key_column = key_column
    def validate(self,df):
        actual_columns = set(df.columns)
        missing = self.required_columns - actual_columns 
        extra = actual_columns - self.required_columns
        if len(missing) > 0:
            logger.error(f"There is column that are not in the data file ({missing})")
            raise ValueError(f"There is column that are not in the data file ({missing})")
        if len(extra) > 0:
            logger.warning(f"There is some extra column ({extra})")
        if len(df) == 0:
            logger.warning("The data has no row")
            return
        if self.key_column is not None:
            count = 0
            for value in df[self.key_column]:
                if value.strip() == "":
                    count += 1
            if count > 0:
                logger.warning(f"There is {count} empty / missing value in column : {self.key_column}")
        logger.info(f"There is {len(df)} number of rows that have been checked")

