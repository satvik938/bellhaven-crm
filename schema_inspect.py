import json
from crm_client import CRMClient

def main():
    client = CRMClient()
    matches = client.search_accounts("bellhaven")
    print(f"Found {len(matches)} accounts for q=bellhaven")
    for row in matches[:10]:
        print(json.dumps(row, indent=2, default=str))

    if matches:
        print("\nAvailable fields:")
        print(sorted(matches[0].keys()))

if __name__ == "__main__":
    main()
