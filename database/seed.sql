-- CRM Platform Initial Database Seed Script
-- Compatible with SQLite and PostgreSQL

-- 1. Insert Initial Users
-- Default password for all seed accounts is: admin123 (bcrypt hash)
INSERT INTO users (id, email, hashed_password, full_name, role, is_active, created_at, updated_at)
VALUES 
(1, 'alex.mercer@apexcloud.io', '$2b$12$e8YQdvyG6VwGekYy6sA6quNvy5Jq9J0r1d5XfKj7QYmQx9zB9eMme', 'Alex Mercer', 'admin', 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
(2, 'sarah.chen@apexcloud.io', '$2b$12$e8YQdvyG6VwGekYy6sA6quNvy5Jq9J0r1d5XfKj7QYmQx9zB9eMme', 'Sarah Chen', 'sales_rep', 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
(3, 'marcus.vance@apexcloud.io', '$2b$12$e8YQdvyG6VwGekYy6sA6quNvy5Jq9J0r1d5XfKj7QYmQx9zB9eMme', 'Marcus Vance', 'sales_rep', 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);

-- 2. Insert Qualified Prospects & Deals
INSERT INTO prospects (id, first_name, last_name, email, phone, company, title, industry, deal_value, stage, score, priority, source, notes, ai_summary, next_action_recommendation, owner_id, last_contacted_at, created_at, updated_at)
VALUES
(1, 'Elena', 'Rostova', 'elena.rostova@vanguardfintech.com', '+1 (415) 890-1244', 'Vanguard FinTech', 'VP of Revenue Operations', 'Financial Technology', 85000.0, 'negotiation', 92, 'critical', 'Inbound Enterprise', 'Evaluating enterprise tier for 250 sales reps. Legal reviewing MSA.', 'High-urgency enterprise opportunity with strong executive buy-in. Key focus on SOC2 compliance and automated call summaries.', 'Send final master service agreement and schedule contract signing meeting', 2, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
(2, 'David', 'Sterling', 'dsterling@nexuslogistics.co', '+1 (312) 554-9812', 'Nexus Logistics', 'Chief Operating Officer', 'Supply Chain & Logistics', 45000.0, 'proposal', 78, 'high', 'Outbound Campaign', 'Looking to replace legacy CRM. Demo completed with positive feedback.', 'Qualified prospect with budget allocated for Q3 migration. Requesting custom ERP integration quote.', 'Deliver revised proposal with volume discounts and implementation roadmap', 2, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
(3, 'Sophia', 'Kowalski', 'sophia@hyperionbiotech.io', '+1 (617) 420-7731', 'Hyperion BioTech', 'Director of Commercial Strategy', 'Biotechnology', 62000.0, 'qualified', 84, 'high', 'Partner Referral', 'Needs automated pipeline intelligence for genomics clinical trial sales team.', 'Strong product-market fit. Stakeholders impressed with AI lead scoring and predictive alerts.', 'Coordinate technical architecture review with CTO and Head of Compliance', 3, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
(4, 'Michael', 'Chang', 'm.chang@solarenergypartners.net', '+1 (206) 912-3341', 'Solar Energy Partners', 'Head of Business Development', 'Renewable Energy', 28000.0, 'contacted', 56, 'medium', 'Webinar Attendee', 'Attended AI in Sales webinar. Expressed interest in automated email follow-ups.', 'Mid-market prospect exploring efficiency tools for field sales representatives.', 'Send personalized product overview deck and invite to live demo session', 3, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
(5, 'Jessica', 'Alvarez', 'jalvarez@quantumsaas.com', '+1 (512) 781-9920', 'Quantum SaaS Labs', 'Founder & CEO', 'Cloud Software', 120000.0, 'closed_won', 96, 'critical', 'Executive Network', 'Signed 3-year enterprise contract with dedicated support and custom integrations.', 'Key strategic account secured. Onboarding kickoff scheduled with customer success team.', 'Deliver customer onboarding welcome packet and provision user seats', 2, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
(6, 'Thomas', 'Wright', 'twright@orbitalelectronics.com', '+1 (408) 632-1188', 'Orbital Electronics', 'Purchasing Director', 'Hardware Manufacturing', 18000.0, 'lead', 42, 'low', 'Inbound Web Form', 'Downloaded whitepaper on AI workflow automation.', 'Early stage inquiry evaluating several vendor alternatives.', 'Enroll in automated 4-step nurture email sequence', 3, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);

-- 3. Insert Historical and Scheduled Activities
INSERT INTO activities (id, prospect_id, user_id, type, status, title, description, due_date, completed_at, created_at)
VALUES
(1, 1, 2, 'meeting', 'completed', 'Executive Discovery & Security Review', 'Walked through platform architecture and SOC2 compliance certifications with Elena and InfoSec lead.', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
(2, 1, 2, 'meeting', 'pending', 'Final MSA & Pricing Alignment', 'Review final contractual terms with procurement director.', CURRENT_TIMESTAMP, NULL, CURRENT_TIMESTAMP),
(3, 2, 2, 'call', 'completed', 'Discovery Call with COO', 'Discussed current bottlenecks with legacy CRM and team adoption metrics.', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
(4, 2, 2, 'email', 'completed', 'Sent Custom ROI Model & Proposal', 'Delivered detailed spreadsheet modeling 35% time savings across 80 reps.', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
(5, 3, 3, 'meeting', 'completed', 'Technical Deep Dive Demo', 'Demonstrated automated call recording and predictive lead scoring in real-time.', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
(6, 5, 2, 'task', 'completed', 'Finalize Enterprise Agreement Signing', 'All counter-signatures collected via DocuSign.', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);

-- 4. Insert Calls with AI Intelligence Insights
INSERT INTO calls (id, prospect_id, user_id, title, duration_seconds, audio_file_path, transcript, ai_summary, sentiment, sentiment_score, key_objections, action_items, talk_ratio, recorded_at, created_at)
VALUES
(1, 1, 2, 'Enterprise Solution Architecture Review', 1840, NULL, 
'Sarah: Hi Elena, thanks for joining today. I want to make sure we address all security criteria from your team.
Elena: Thanks Sarah. Our chief concern is data isolation and how your AI handles sensitive transaction records.
Sarah: Completely understand. We deploy dedicated tenant isolation with zero data retention for model training.
Elena: That satisfies our compliance checklist. If the pricing proposal aligns with our $85k budget cap, we are ready to move forward with legal next Tuesday.',
'High-intent commercial discussion addressing data governance and tenant security. Elena confirmed budget authorization and readiness to proceed with legal contracts.',
'positive', 0.92, '["Data isolation and SOC2 compliance validation", "Budget cap alignment at $85k"]', '["Deliver final Master Services Agreement by Monday", "Schedule legal contract review meeting for Tuesday"]', 0.38, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),

(2, 2, 2, 'Discovery & Legacy CRM Pain Points', 1210, NULL,
'Sarah: Hello David, great to connect. How is your team currently handling manual logging?
David: It is taking our reps over 2 hours a day. We need something automated. Our main hesitation is the implementation timeline because Q3 is our busiest quarter.
Sarah: Our average enterprise deployment takes under 10 days with automated CSV and API migration.
David: That sounds very reasonable. Can you send over a tailored proposal with implementation milestones?',
'Productive discovery call identifying major workflow pain points with manual data entry. Prospect requested a detailed proposal and implementation roadmap for Q3.',
'positive', 0.82, '["Implementation timeline risk during busy Q3 quarter"]', '["Send revised proposal with milestone roadmap", "Confirm integration details with technical team"]', 0.44, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);

-- 5. Insert Reminders
INSERT INTO reminders (id, user_id, prospect_id, title, description, remind_at, is_completed, created_at)
VALUES
(1, 2, 1, 'Follow up on MSA signature with Elena', 'Check if procurement and legal team completed counter-signatures.', CURRENT_TIMESTAMP, 0, CURRENT_TIMESTAMP),
(2, 2, 2, 'Send updated proposal to David Sterling', 'Include discounted multi-year terms.', CURRENT_TIMESTAMP, 0, CURRENT_TIMESTAMP),
(3, 3, 3, 'Confirm technical demo attendees', 'Ensure biotech compliance engineer is on the invite.', CURRENT_TIMESTAMP, 0, CURRENT_TIMESTAMP);
