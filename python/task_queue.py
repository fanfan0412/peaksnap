# task_queue.py
import sqlite3
import json

DB_FILE = 'tasks.db'

def init_task_db():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute('''
        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            task_type TEXT NOT NULL,
            task_data TEXT NOT NULL,
            status TEXT DEFAULT 'pending',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    conn.commit()
    conn.close()

def add_task(task_type, task_data):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute('''
        INSERT INTO tasks (task_type, task_data, status)
        VALUES (?, ?, 'pending')
    ''', (task_type, json.dumps(task_data)))
    conn.commit()
    conn.close()

def get_pending_tasks(limit=10):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute('''
        SELECT id, task_type, task_data FROM tasks
        WHERE status = 'pending'
        ORDER BY created_at ASC
        LIMIT ?
    ''', (limit,))
    rows = c.fetchall()
    conn.close()
    tasks = []
    for row in rows:
        task_id, task_type, task_data = row
        tasks.append({
            'id': task_id,
            'task_type': task_type,
            'task_data': json.loads(task_data)
        })
    return tasks

def mark_task_done(task_id):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute('''
        UPDATE tasks SET status='done', updated_at=CURRENT_TIMESTAMP WHERE id=?
    ''', (task_id,))
    conn.commit()
    conn.close()

def mark_task_failed(task_id):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute('''
        UPDATE tasks SET status='failed', updated_at=CURRENT_TIMESTAMP WHERE id=?
    ''', (task_id,))
    conn.commit()
    conn.close()

if __name__ == '__main__':
    init_task_db()
    add_task('organize_photos', {'date': '2025.02.02'})
    tasks = get_pending_tasks()
    print(tasks)
