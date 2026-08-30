import sys
import os

sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))
from app.database import SessionLocal
from app.models import User, Prospect, Team, Call, Activity, StaleEvent
from app.services.prospect_service import get_prospects, get_pipeline_metrics, get_related_records_for_prospect
from app.services.manager_service import get_manager_team_dashboard
from app.services.auth_service import authenticate_user, create_access_token
from app.routes.search import global_search

db = SessionLocal()
try:
    print("=" * 60)
    print("NEXUS CRM BACKEND INTEGRATION & DATA VERIFICATION")
    print("=" * 60)

    # 1. Testing Auth
    print("\n[1/6] Testing Authentication...")
    admin = authenticate_user(db, "alex.mercer@apexcloud.io", "admin123")
    assert admin is not None, "Admin authentication failed!"
    print(f"  [OK] Admin User: {admin.full_name} ({admin.role.value}) authenticated successfully.")
    
    rep = authenticate_user(db, "anna.snelling@apexcloud.io", "rep12345")
    assert rep is not None, "Sales Rep authentication failed!"
    print(f"  [OK] Sales Rep User: {rep.full_name} ({rep.role.value}) authenticated successfully.")

    mgr = authenticate_user(db, "dustin.brinkmann@apexcloud.io", "admin123")
    assert mgr is not None, "Manager authentication failed!"
    print(f"  [OK] Manager User: {mgr.full_name} ({mgr.role.value}) authenticated successfully.")

    # 2. Testing Prospects Query
    print("\n[2/6] Testing Prospects List & Pagination...")
    items, total = get_prospects(db, skip=0, limit=20, organization_id=1)
    assert total == 8800, f"Expected 8800 prospects, got {total}"
    assert len(items) == 20, f"Expected 20 items on page 1, got {len(items)}"
    print(f"  [OK] Total database prospects: {total:,}")
    print(f"  [OK] Sample Lead #1: {items[0].first_name} {items[0].last_name} | {items[0].company} | Stage: {items[0].stage.value} | ${items[0].deal_value:,.2f} | Score: {items[0].score}")

    # 3. Testing Pipeline Metrics
    print("\n[3/6] Testing Pipeline Metrics & Aggregations...")
    metrics = get_pipeline_metrics(db, organization_id=1)
    print(f"  [OK] Total Prospects: {metrics.total_prospects:,}")
    print(f"  [OK] Total Pipeline Value: ${metrics.total_pipeline_value:,.2f}")
    print(f"  [OK] Total Lifetime Value: ${metrics.total_deal_value:,.2f}")
    print(f"  [OK] Average Lead Score: {metrics.average_score}")
    print(f"  [OK] Win Rate Conversion: {metrics.conversion_rate}%")
    print("  [OK] Breakdown by 7 standard pipeline stages:")
    for stg, info in metrics.by_stage.items():
        print(f"      - {stg.replace('_', ' ').title():14}: {info['count']:>5} deals | ${info['deal_value']:>12,.2f}")

    # 4. Testing Manager Dashboard
    print("\n[4/6] Testing Manager & Team Intelligence Dashboard...")
    mgr_data = get_manager_team_dashboard(db, organization_id=1)
    print(f"  [OK] Active Deals Tracked: {mgr_data['overview']['active_leads']:,}")
    print(f"  [OK] Stale Leads Identified: {mgr_data['overview']['stale_leads']:,}")
    print(f"  [OK] High / Critical Priority Deals: {mgr_data['overview']['high_priority_leads']:,}")
    print(f"  [OK] Active Sales Reps Tracked: {len(mgr_data['rep_performance'])}")
    top_rep = mgr_data['rep_performance'][0]
    print(f"  [OK] Sample Rep Stats: {top_rep['full_name']} ({top_rep['email']}) -> Active Deals: {top_rep['active_prospects']}, Compliance: {top_rep['compliance_pct']}%")

    # 5. Testing Related Records & Company Info
    print("\n[5/6] Testing Prospect Drilldown & Related Company Info...")
    related = get_related_records_for_prospect(db, prospect_id=1, organization_id=1)
    assert related is not None, "Related records lookup failed!"
    print(f"  [OK] Company: {related.company.name} (Industry: {related.company.industry})")
    print(f"  [OK] Total Account Value: ${related.company.total_deal_value:,.2f}")
    print(f"  [OK] Associated Contacts at Company: {len(related.contacts)}")
    print(f"  [OK] Associated Deals: {len(related.deals)}")

    # 6. Testing Search
    print("\n[6/6] Testing Omni-Search API...")
    search_res = global_search(q="Acme", limit=10, db=db, current_user=admin)
    print(f"  [OK] Search for 'Acme': {search_res['total']} total hits across prospects & deals.")
    assert len(search_res['prospects']) > 0 or len(search_res['deals']) > 0, "Expected search results for 'Acme'"

    print("\n" + "=" * 60)
    print("ALL CRM BACKEND & DATABASE VERIFICATIONS COMPLETED SUCCESSFULLY!")
    print("=" * 60)

finally:
    db.close()
