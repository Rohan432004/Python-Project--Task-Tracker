"""
task_tracker.py

AI-Powered Task Tracker (single-file CLI).
Requirements: pandas

Features:
- Add / Edit / Delete tasks
- Save / Load tasks to CSV
- View / Filter / Search tasks
- Update status (To-Do, In Progress, Completed)
- Analytics: completion rate, overdue tasks, priority distribution
- AI suggestions: heuristic fallback (recommends urgent tasks, rebalancing)
- Extra: tags (categorization) and text search

Data model (CSV columns):
task_id,title,description,project_id,category,assignee,created_at,start_date,due_date,
priority,status,estimated_time_hours,time_spent_hours,subtasks,recurrence,reminder_datetime,
tags,dependencies,comments_count,completed_at,difficulty_level,actual_duration_hours
"""
import os
import sys
import csv
import pandas as pd
from datetime import datetime, timedelta
import textwrap
import uuid
import json
import math

CSV_PATH_DEFAULT = "Task_Tracker_Dataset.csv"
DATE_FMT = "%Y-%m-%d"          # due_date/start_date format in CSV
TS_FMT = "%Y-%m-%dT%H:%M:%S"   # created_at / completed_at format

PRIORITIES = ["Low", "Medium", "High", "Critical"]
STATUSES = ["To-Do", "In Progress", "Completed", "Overdue"]

def now_ts():
    return datetime.now().strftime(TS_FMT)

def parse_date(s):
    if not s or pd.isna(s):
        return None
    for fmt in (DATE_FMT, TS_FMT, "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.strptime(str(s), fmt)
        except Exception:
            continue
    # last resort: pandas
    try:
        return pd.to_datetime(s)
    except Exception:
        return None

def ensure_df_columns(df):
    cols = [
        "task_id","title","description","project_id","category","assignee","created_at",
        "start_date","due_date","priority","status","estimated_time_hours","time_spent_hours",
        "subtasks","recurrence","reminder_datetime","tags","dependencies","comments_count",
        "completed_at","difficulty_level","actual_duration_hours"
    ]
    for c in cols:
        if c not in df.columns:
            df[c] = ""
    return df[cols]

def load_tasks(path=CSV_PATH_DEFAULT):
    if os.path.exists(path):
        df = pd.read_csv(path, dtype=str)
        df = ensure_df_columns(df)
        return df
    else:
        df = pd.DataFrame(columns=[
            "task_id","title","description","project_id","category","assignee","created_at",
            "start_date","due_date","priority","status","estimated_time_hours","time_spent_hours",
            "subtasks","recurrence","reminder_datetime","tags","dependencies","comments_count",
            "completed_at","difficulty_level","actual_duration_hours"
        ])
        return df

def save_tasks(df, path=CSV_PATH_DEFAULT):
    df.to_csv(path, index=False)
    print(f"Saved {len(df)} tasks to {path}")

def generate_task_id():
    return str(uuid.uuid4())[:8]

def input_date(prompt):
    while True:
        s = input(prompt + f" (YYYY-MM-DD or blank): ").strip()
        if s == "":
            return ""
        d = parse_date(s)
        if d:
            return d.strftime(DATE_FMT)
        print("Invalid date format. Try again.")

def choose_from(prompt, options, allow_blank=False):
    text = f"{prompt} {options}: "
    while True:
        s = input(text).strip()
        if allow_blank and s == "":
            return ""
        if s in options:
            return s
        print("Invalid choice. Choose one of:", options)

def add_task(df):
    print("\n=== Add Task ===")
    title = input("Title: ").strip()
    if not title:
        print("Task title required.")
        return df
    description = input("Description: ").strip()
    project_id = input("Project ID (optional): ").strip()
    category = input("Category (optional): ").strip()
    assignee = input("Assignee (optional): ").strip()
    start_date = input_date("Start date")
    due_date = input_date("Due date")
    priority = choose_from("Priority", PRIORITIES, allow_blank=True) or "Medium"
    status = choose_from("Status", STATUSES, allow_blank=True) or "To-Do"
    estimated_time = input("Estimated hours (optional, number): ").strip()
    estimated_time = float(estimated_time) if estimated_time else 0.0
    tags = input("Tags (comma-separated): ").strip()
    subtasks = input("Subtasks as JSON list (optional) e.g. [{\"id\":1,\"title\":\"x\"}] or blank: ").strip()
    if subtasks == "":
        subtasks = "[]"
    task = {
        "task_id": generate_task_id(),
        "title": title,
        "description": description,
        "project_id": project_id,
        "category": category,
        "assignee": assignee,
        "created_at": now_ts(),
        "start_date": start_date,
        "due_date": due_date,
        "priority": priority,
        "status": status,
        "estimated_time_hours": estimated_time,
        "time_spent_hours": 0.0,
        "subtasks": subtasks,
        "recurrence": "",
        "reminder_datetime": "",
        "tags": tags,
        "dependencies": "",
        "comments_count": 0,
        "completed_at": "",
        "difficulty_level": "",
        "actual_duration_hours": 0.0
    }
    df2 = df._append(task, ignore_index=True)
    print(f"Added task {task['task_id']}: {title}")
    return df2

def find_task(df, task_id_or_title):
    # try by id then by title substring
    r = df[df['task_id'] == task_id_or_title]
    if not r.empty:
        return r.index[0]
    matches = df[df['title'].str.contains(task_id_or_title, case=False, na=False)]
    if len(matches) == 1:
        return matches.index[0]
    if len(matches) > 1:
        print("Multiple matches found:")
        print(matches[['task_id','title','assignee','status','due_date']])
        print("Please give exact task_id to select.")
        return None
    print("No task found by id or title substring.")
    return None

def edit_task(df):
    print("\n=== Edit Task ===")
    key = input("Enter task_id or title substring: ").strip()
    idx = find_task(df, key)
    if idx is None:
        return df
    row = df.loc[idx].to_dict()
    print("Current values (blank to keep):")
    for field in ["title","description","project_id","category","assignee","start_date","due_date","priority","status","estimated_time_hours","tags"]:
        cur = row.get(field, "")
        val = input(f"{field} [{cur}]: ").strip()
        if val != "":
            df.at[idx, field] = val
    print("Task updated.")
    return df

def delete_task(df):
    print("\n=== Delete Task ===")
    key = input("Enter task_id or title substring: ").strip()
    idx = find_task(df, key)
    if idx is None:
        return df
    title = df.at[idx, "title"]
    confirm = input(f"Confirm delete task '{title}'? (y/N): ").strip().lower()
    if confirm == 'y':
        df = df.drop(index=idx).reset_index(drop=True)
        print("Deleted.")
    else:
        print("Cancelled.")
    return df

def list_tasks(df, filters=None, sort_by=None, limit=50):
    df2 = df.copy()
    if filters:
        for k, v in filters.items():
            if k == "due_before":
                d = parse_date(v)
                if d:
                    df2 = df2[df2['due_date'].apply(lambda x: parse_date(x) if x else None).apply(lambda dt: dt and dt.date() <= d.date() if dt else False)]
            elif k == "status":
                df2 = df2[df2['status'] == v]
            elif k == "priority":
                df2 = df2[df2['priority'] == v]
            elif k == "assignee":
                df2 = df2[df2['assignee'] == v]
            elif k == "tag":
                df2 = df2[df2['tags'].str.contains(v, na=False)]
    if sort_by and sort_by in df2.columns:
        df2 = df2.sort_values(by=sort_by)
    if df2.empty:
        print("No tasks found.")
        return
    # pretty print
    display_cols = ['task_id','title','assignee','status','priority','due_date','tags','project_id']
    print(df2[display_cols].head(limit).to_string(index=False))

def update_status(df):
    print("\n=== Update Task Status ===")
    key = input("Enter task_id or title substring: ").strip()
    idx = find_task(df, key)
    if idx is None:
        return df
    print("Current status:", df.at[idx, "status"])
    new_status = choose_from("New status", STATUSES)
    df.at[idx, "status"] = new_status
    if new_status == "Completed":
        df.at[idx, "completed_at"] = now_ts()
    print("Status updated.")
    return df

def simple_search(df):
    print("\n=== Search Tasks ===")
    q = input("Keyword (search title + description + tags): ").strip()
    if not q:
        print("Empty query.")
        return
    hits = df[
        df['title'].str.contains(q, case=False, na=False) |
        df['description'].str.contains(q, case=False, na=False) |
        df['tags'].str.contains(q, case=False, na=False)
    ]
    if hits.empty:
        print("No matches.")
    else:
        print(hits[['task_id','title','assignee','status','priority','due_date','tags']].to_string(index=False))

def analytics(df):
    print("\n=== Analytics ===")
    total = len(df)
    completed = len(df[df['status'] == 'Completed'])
    completion_rate = (completed / total * 100) if total else 0.0
    print(f"Total tasks: {total}, Completed: {completed}, Completion rate: {completion_rate:.1f}%")
    # overdue
    today = datetime.now().date()
    def is_overdue(row):
        if row['status'] == 'Completed':
            return False
        dd = parse_date(row['due_date'])
        return dd and dd.date() < today
    df['is_overdue'] = df.apply(is_overdue, axis=1)
    overdue_count = df['is_overdue'].sum()
    print(f"Overdue tasks: {overdue_count}")
    if overdue_count:
        print(df[df['is_overdue']][['task_id','title','assignee','due_date','priority']].to_string(index=False))
    # priority distribution
    print("\nPriority distribution:")
    print(df['priority'].value_counts().to_string())
    # per-assignee workload (pending tasks)
    pending = df[df['status'] != 'Completed']
    workload = pending.groupby('assignee').size().sort_values(ascending=False)
    print("\nPending tasks per assignee (top):")
    print(workload.head(10).to_string())

def heuristic_ai_suggestions(df, limit=5):
    """
    If no external AI key is provided, use heuristics:
    - Tasks with highest priority and soonest due date
    - Tasks that are overdue
    - Rebalance suggestions if one assignee has many pending tasks
    Returns a list of suggestion strings.
    """
    suggestions = []
    today = datetime.now().date()
    pending = df[df['status'] != 'Completed'].copy()
    # mark urgency score: priority weight + inverse days to due date
    prio_weight = { "Critical": 4, "High": 3, "Medium": 2, "Low": 1 }
    def urgency(row):
        p = prio_weight.get(row.get('priority','Medium'), 2)
        dd = parse_date(row.get('due_date'))
        days = (dd.date() - today).days if dd else 999
        inv_days = (1 / (days+1)) if days >= 0 else 10  # overdue => very urgent
        return p * 10 + inv_days * 10
    if pending.empty:
        return ["No pending tasks — you're all clear!"]
    pending['urgency'] = pending.apply(urgency, axis=1)
    top = pending.sort_values(by='urgency', ascending=False).head(limit)
    for _, r in top.iterrows():
        dd = r['due_date'] or "no due date"
        suggestions.append(f"Work on '{r['title']}' (id={r['task_id']}) — priority {r['priority']}, due {dd}, assignee={r['assignee']}")
    # check workload imbalance
    pending_by_assignee = pending.groupby('assignee').size()
    if not pending_by_assignee.empty:
        max_assignee = pending_by_assignee.idxmax()
        max_count = pending_by_assignee.max()
        avg = pending_by_assignee.mean()
        if max_count > max(3, math.ceil(avg*1.8)):
            suggestions.append(f"Assignee '{max_assignee}' has {max_count} pending tasks (above average {avg:.1f}). Consider rebalancing.")
    return suggestions

def ai_suggestions_with_api(df, api_key, provider="example"):
    """
    Stub example showing where to integrate a real AI API.
    This function doesn't call external services by default, but shows the structure.
    """
    # SAFETY: we don't perform network calls in this example.
    # If you have an API key and want real AI suggestions, implement a call here.
    # Example pseudocode (uncomment & implement with actual provider & requests):
    #
    # import requests
    # payload = { "tasks": df.to_dict(orient="records"), "prompt": "Give top 5 suggestions" }
    # resp = requests.post("https://api.yourprovider.com/generate", json=payload, headers={"Authorization": f"Bearer {api_key}"})
    # return resp.json()['suggestions']
    #
    return heuristic_ai_suggestions(df)

def show_menu():
    print(textwrap.dedent("""
    === AI-Powered Task Tracker ===
    1) Add task
    2) Edit task
    3) Delete task
    4) List tasks
    5) Update task status
    6) Search tasks
    7) Analytics (completion, overdue, priority)
    8) AI Suggestions
    9) Save tasks
    10) Load tasks
    11) Export filtered view to CSV
    12) Quick populate sample data
    0) Exit
    """))

def export_filtered_view(df):
    print("\n=== Export Filtered View ===")
    f = input("Tag filter (leave blank for none): ").strip()
    df2 = df
    if f:
        df2 = df[df['tags'].str.contains(f, na=False)]
    out = input("Output CSV filename (default exported_tasks.csv): ").strip() or "exported_tasks.csv"
    df2.to_csv(out, index=False)
    print(f"Exported {len(df2)} rows to {out}")

def quick_populate_sample(df):
    # add a few sample tasks for testing
    samples = [
        {"title":"Draft project proposal","description":"Write scope and milestones","project_id":"PJT-001","category":"Planning","assignee":"Alice","start_date":(datetime.now()-timedelta(days=5)).strftime(DATE_FMT),"due_date":(datetime.now()+timedelta(days=2)).strftime(DATE_FMT),"priority":"High","status":"In Progress","tags":"proposal,planning"},
        {"title":"Design DB schema","description":"ER diagram and normalization","project_id":"PJT-001","category":"Design","assignee":"Bob","start_date":(datetime.now()-timedelta(days=2)).strftime(DATE_FMT),"due_date":(datetime.now()+timedelta(days=10)).strftime(DATE_FMT),"priority":"High","status":"To-Do","tags":"database,design"},
        {"title":"Fix reminder bug","description":"Investigate reminders failing for daily recurrence","project_id":"PJT-001","category":"Maintenance","assignee":"Ivy","start_date":(datetime.now()-timedelta(days=10)).strftime(DATE_FMT),"due_date":(datetime.now()-timedelta(days=1)).strftime(DATE_FMT),"priority":"Critical","status":"To-Do","tags":"bug,reminder"},
        {"title":"Onboard new member","description":"Create onboarding doc & schedule meeting","project_id":"PJT-002","category":"HR","assignee":"Alice","start_date":(datetime.now()).strftime(DATE_FMT),"due_date":(datetime.now()+timedelta(days=5)).strftime(DATE_FMT),"priority":"Medium","status":"In Progress","tags":"onboarding,hr"}
    ]
    for s in samples:
        task = {
            "task_id": generate_task_id(),
            "title": s['title'],
            "description": s['description'],
            "project_id": s['project_id'],
            "category": s['category'],
            "assignee": s['assignee'],
            "created_at": now_ts(),
            "start_date": s['start_date'],
            "due_date": s['due_date'],
            "priority": s['priority'],
            "status": s['status'],
            "estimated_time_hours": 3.0,
            "time_spent_hours": 0.0,
            "subtasks": "[]",
            "recurrence": "",
            "reminder_datetime": "",
            "tags": s['tags'],
            "dependencies": "",
            "comments_count": 0,
            "completed_at": "",
            "difficulty_level": "",
            "actual_duration_hours": 0.0
        }
        df = df.append(task, ignore_index=True)
    print(f"Added {len(samples)} sample tasks.")
    return df

def load_or_prompt(path=CSV_PATH_DEFAULT):
    if os.path.exists(path):
        df = load_tasks(path)
        print(f"Loaded {len(df)} tasks from {path}")
        return df
    else:
        print(f"No existing {path} found. Starting with empty dataset.")
        return load_tasks(path)

def main():
    df = load_or_prompt()
    while True:
        show_menu()
        choice = input("Choose option: ").strip()
        if choice == '1':
            df = add_task(df)
        elif choice == '2':
            df = edit_task(df)
        elif choice == '3':
            df = delete_task(df)
        elif choice == '4':
            print("Filters: leave blank to skip.")
            status = input("Filter by status (To-Do, In Progress, Completed): ").strip()
            priority = input("Filter by priority (Low, Medium, High, Critical): ").strip()
            due_before = input("Filter due before date (YYYY-MM-DD): ").strip()
            assignee = input("Filter by assignee: ").strip()
            tag = input("Filter by tag keyword: ").strip()
            filters = {}
            if status: filters['status'] = status
            if priority: filters['priority'] = priority
            if due_before: filters['due_before'] = due_before
            if assignee: filters['assignee'] = assignee
            if tag: filters['tag'] = tag
            list_tasks(df, filters=filters, sort_by='due_date')
        elif choice == '5':
            df = update_status(df)
        elif choice == '6':
            simple_search(df)
        elif choice == '7':
            analytics(df)
        elif choice == '8':
            # prefer real AI if API key present
            api_key = os.getenv("AI_API_KEY") or os.getenv("GROQ_API_KEY")
            if api_key:
                print("Using external AI provider (API key found) for suggestions...")
                suggestions = ai_suggestions_with_api(df, api_key)
            else:
                print("No AI API key found — using heuristic suggestions.")
                suggestions = heuristic_ai_suggestions(df)
            print("\nAI Suggestions:")
            for s in suggestions:
                print(" -", s)
        elif choice == '9':
            path = input(f"Save to CSV path (default {CSV_PATH_DEFAULT}): ").strip() or CSV_PATH_DEFAULT
            save_tasks(df, path)
        elif choice == '10':
            path = input(f"Load CSV path (default {CSV_PATH_DEFAULT}): ").strip() or CSV_PATH_DEFAULT
            df = load_tasks(path)
            print(f"Loaded {len(df)} tasks.")
        elif choice == '11':
            export_filtered_view(df)
        elif choice == '12':
            df = quick_populate_sample(df)
        elif choice == '0':
            print("Exit. Do you want to save before exiting? (y/N)")
            if input().lower() == 'y':
                save_tasks(df, CSV_PATH_DEFAULT)
            print("Bye.")
            break
        else:
            print("Unknown option. Try again.")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nInterrupted. Exiting.")