import gspread
from google.oauth2.service_account import Credentials

class GSpreadClient:
    def __init__(self, credential_path, sheet_name):
        try:
            scopes = [
                "https://www.googleapis.com/auth/spreadsheets",
                "https://www.googleapis.com/auth/drive",
            ]
            creds = Credentials.from_service_account_file(credential_path, scopes=scopes)
            self.client = gspread.authorize(creds)
            self.sheet = self.client.open(sheet_name).sheet1
            print("Google Sheet connected successfully")
        except Exception as e:
            print(f"Failed to connect to Google Sheet: {e}")
            self.client = None
            self.sheet = None

    def add_row(self, data):
        """
        Adds a new row to the sheet.
        data should be a list of values.
        """
        if self.sheet:
            try:
                self.sheet.append_row(data)
                print("Appended row to Google Sheet")
            except Exception as e:
                print(f"Failed to append row to Google Sheet: {e}")