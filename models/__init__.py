from models.base import Base, MIN_MATCH_SIMILARITY
from models.user import User, ROLES, DEFAULT_ROLE, list_users, list_user_names, get_user, get_user_by_email, create_user, update_user, update_user_role, set_visible_to_employers, \
    acknowledge_instructions, list_customer_accounts
from models.customer import (
    Customer,
    list_customers,
    count_customers,
    get_customer,
    create_customer,
    update_customer,
    delete_customer,
)
from models.job import Job, list_jobs, count_jobs, count_active_jobs, count_active_matches, get_job, get_active_job, create_job, update_job, delete_job, find_matching_jobs, job_similarity, user_match_similarities, job_match_counts
from models.resume import Resume, create_resume, get_resume, get_resume_by_file, list_resumes_for_user, delete_resume, find_matching_resumes
from models.match_explanation import MatchExplanation, get_match_explanation, save_match_explanation
from models.cover_letter import CoverLetter, create_cover_letter, get_cover_letter, list_cover_letters, delete_cover_letter
from models.assistant_guard import (
    AssistantRequest,
    AssistantBan,
    log_assistant_request,
    update_assistant_request,
    assistant_request_times,
    active_assistant_ban,
    create_assistant_bans,
    purge_assistant_guard_data,
    db_now,
)
from models.login_guard import LoginFailure, record_login_failure, login_failure_times, clear_login_failures, purge_login_failures
from models.account import delete_user_account, export_user_rows, count_admins
from models.review_request import (ReviewRequest, create_review_request, count_open_review_requests,
                                   list_review_requests, get_review_request, resolve_review_request, admin_emails)
from models.job_report import (JobReport, create_job_report, count_recent_job_reports, count_open_job_reports,
                               list_job_reports, get_job_report, decide_job_report, mark_job_report_notified,
                               customer_emails, purge_job_reports)
from models.ai_log import (AiDecisionLog, AccessLog, add_ai_decision, add_access, list_ai_decisions, list_access,
                           logs_about_user, purge_ai_logs, names_for)
from models.retention import UserActivity, touch_user_activity, last_seen_by_user, purge_deleted, purge_deleted_jobs, job_document_links, inactive_users, mark_inactivity_warned
