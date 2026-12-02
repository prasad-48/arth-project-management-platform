import { useEffect, useState } from 'react'
import { projectApi, taskApi } from './api/client.js'
import { AuthProvider, useAuth } from './context/AuthContext.jsx'

const STATUS_OPTIONS = ['Todo', 'In Progress', 'Completed']
const PRIORITY_OPTIONS = ['Low', 'Medium', 'High']

function getRoute() {
  const hash = window.location.hash || '#/dashboard'
  const parts = hash.replace(/^#/, '').split('/').filter(Boolean)
  return { page: parts[0] || 'dashboard', id: parts[1] || null }
}

function navigate(path) {
  window.location.hash = `#${path}`
}

function StatusBadge({ status }) {
  const className = status?.toLowerCase().replaceAll(' ', '-') || 'todo'
  return <span className={`badge badge-${className}`}>{status}</span>
}

function PriorityBadge({ priority }) {
  return <span className={`badge badge-priority-${priority?.toLowerCase()}`}>{priority}</span>
}

function Loading() {
  return <div className="loading-state">Loading…</div>
}

function ErrorMessage({ error, onRetry }) {
  if (!error) return null
  return (
    <div className="error-state">
      <span>{error}</span>
      {onRetry && <button type="button" className="button button-ghost" onClick={onRetry}>Retry</button>}
    </div>
  )
}

function AuthScreen() {
  const { login, register } = useAuth()
  const [mode, setMode] = useState('login')
  const [form, setForm] = useState({ name: '', email: '', password: '' })
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const update = (event) => setForm((current) => ({ ...current, [event.target.name]: event.target.value }))

  const submit = async (event) => {
    event.preventDefault()
    setError('')
    if (!form.email.trim() || !form.password) {
      setError('Email and password are required.')
      return
    }
    if (mode === 'register' && form.name.trim().length < 1) {
      setError('Name is required.')
      return
    }
    setBusy(true)
    try {
      if (mode === 'register') {
        await register({ name: form.name.trim(), email: form.email.trim(), password: form.password })
        await login({ email: form.email.trim(), password: form.password })
      } else {
        await login({ email: form.email.trim(), password: form.password })
      }
      navigate('/dashboard')
    } catch (requestError) {
      setError(requestError.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <main className="auth-page">
      <section className="auth-card">
        <div className="brand-mark">A</div>
        <h1>ARTH</h1>
        <p className="muted">Project management workspace</p>
        <div className="segmented">
          <button type="button" className={mode === 'login' ? 'active' : ''} onClick={() => setMode('login')}>Login</button>
          <button type="button" className={mode === 'register' ? 'active' : ''} onClick={() => setMode('register')}>Register</button>
        </div>
        <form onSubmit={submit} className="form-stack">
          {mode === 'register' && (
            <label>Name<input name="name" value={form.name} onChange={update} autoComplete="name" /></label>
          )}
          <label>Email<input name="email" type="email" value={form.email} onChange={update} autoComplete="email" /></label>
          <label>Password<input name="password" type="password" value={form.password} onChange={update} autoComplete={mode === 'login' ? 'current-password' : 'new-password'} /></label>
          {error && <div className="error-state"><span>{error}</span></div>}
          <button className="button button-primary" type="submit" disabled={busy}>{busy ? 'Please wait…' : mode === 'login' ? 'Login' : 'Create account'}</button>
        </form>
      </section>
    </main>
  )
}

function Dashboard() {
  const [projects, setProjects] = useState([])
  const [stats, setStats] = useState({ projects: 0, active: 0, tasks: 0, completed: 0, pending: 0 })
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const load = async () => {
    setLoading(true)
    setError('')
    try {
      const projectList = await projectApi.list()
      setProjects(projectList)
      let taskCount = 0
      let completed = 0
      let active = 0

      await Promise.all(projectList.map(async (project) => {
        let projectTasks = []
        let pageNumber = 1
        let totalPages = 1

        do {
          const page = await taskApi.list(project.id, { page: pageNumber, page_size: 100 })
          projectTasks = projectTasks.concat(page.items || [])
          totalPages = page.total_pages || 0
          pageNumber += 1
        } while (pageNumber <= totalPages)

        taskCount += projectTasks.length
        completed += projectTasks.filter((task) => task.status === 'Completed').length
        if (projectTasks.some((task) => task.status !== 'Completed')) active += 1
      }))

      setStats({ projects: projectList.length, active, tasks: taskCount, completed, pending: taskCount - completed })
    } catch (requestError) {
      setError(requestError.message)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { load() }, [])

  return (
    <main className="content">
      <div className="page-header"><div><p className="eyebrow">Overview</p><h1>Dashboard</h1></div></div>
      <ErrorMessage error={error} onRetry={load} />
      {loading ? <Loading /> : (
        <>
          <section className="stats-grid">
            <StatCard label="Projects" value={stats.projects} />
            <StatCard label="Active projects" value={stats.active} />
            <StatCard label="Tasks" value={stats.tasks} />
            <StatCard label="Completed" value={stats.completed} />
            <StatCard label="Pending" value={stats.pending} />
          </section>
          <section className="panel">
            <div className="panel-header"><h2>Recent projects</h2><button className="button button-primary" onClick={() => navigate('/projects')}>View all</button></div>
            {projects.length === 0 ? <div className="empty-state">No projects yet.</div> : (
              <div className="project-list compact">
                {projects.slice(0, 6).map((project) => (
                  <button type="button" className="project-row" key={project.id} onClick={() => navigate(`/projects/${project.id}`)}>
                    <span className="project-icon">{project.name.slice(0, 1).toUpperCase()}</span>
                    <span><strong>{project.name}</strong><small>{project.description || 'No description'}</small></span>
                  </button>
                ))}
              </div>
            )}
          </section>
        </>
      )}
    </main>
  )
}

function StatCard({ label, value }) {
  return <article className="stat-card"><span>{label}</span><strong>{value}</strong></article>
}

function Projects() {
  const [projects, setProjects] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [showCreate, setShowCreate] = useState(false)
  const [form, setForm] = useState({ name: '', description: '' })
  const [saving, setSaving] = useState(false)

  const load = async () => {
    setLoading(true)
    setError('')
    try { setProjects(await projectApi.list()) } catch (requestError) { setError(requestError.message) } finally { setLoading(false) }
  }

  useEffect(() => { load() }, [])

  const create = async (event) => {
    event.preventDefault()
    if (!form.name.trim()) return setError('Project name is required.')
    setSaving(true)
    setError('')
    try {
      await projectApi.create({ name: form.name.trim(), description: form.description.trim() || null })
      setForm({ name: '', description: '' })
      setShowCreate(false)
      await load()
    } catch (requestError) { setError(requestError.message) } finally { setSaving(false) }
  }

  return (
    <main className="content">
      <div className="page-header"><div><p className="eyebrow">Workspace</p><h1>Projects</h1></div><button className="button button-primary" onClick={() => setShowCreate(true)}>New project</button></div>
      <ErrorMessage error={error} onRetry={load} />
      {showCreate && (
        <form className="panel form-panel" onSubmit={create}>
          <h2>Create project</h2>
          <label>Name<input value={form.name} onChange={(event) => setForm({ ...form, name: event.target.value })} maxLength={150} /></label>
          <label>Description<textarea value={form.description} onChange={(event) => setForm({ ...form, description: event.target.value })} /></label>
          <div className="form-actions"><button type="button" className="button button-ghost" onClick={() => setShowCreate(false)}>Cancel</button><button className="button button-primary" disabled={saving}>{saving ? 'Creating…' : 'Create'}</button></div>
        </form>
      )}
      {loading ? <Loading /> : projects.length === 0 ? <div className="empty-state panel">No projects yet. Create your first project.</div> : (
        <section className="project-grid">
          {projects.map((project) => (
            <button type="button" className="project-card" key={project.id} onClick={() => navigate(`/projects/${project.id}`)}>
              <span className="project-icon">{project.name.slice(0, 1).toUpperCase()}</span>
              <h2>{project.name}</h2>
              <p>{project.description || 'No description'}</p>
            </button>
          ))}
        </section>
      )}
    </main>
  )
}

function ProjectDetail({ projectId }) {
  const { user } = useAuth()
  const [project, setProject] = useState(null)
  const [tasks, setTasks] = useState([])
  const [pagination, setPagination] = useState({ total: 0, page: 1, page_size: 10, total_pages: 0 })
  const [filters, setFilters] = useState({ search: '', status: '', priority: '', page: 1, page_size: 10 })
  const [loading, setLoading] = useState(true)
  const [taskLoading, setTaskLoading] = useState(false)
  const [error, setError] = useState('')
  const [taskForm, setTaskForm] = useState({ title: '', description: '', assignee_id: '', priority: 'Medium', due_date: '' })
  const [editingTask, setEditingTask] = useState(null)
  const [memberId, setMemberId] = useState('')

  const loadProject = async () => {
    setLoading(true)
    setError('')
    try { setProject(await projectApi.detail(projectId)) } catch (requestError) { setError(requestError.message) } finally { setLoading(false) }
  }

  const loadTasks = async (params = filters) => {
    setTaskLoading(true)
    setError('')
    try {
      const data = await taskApi.list(projectId, params)
      setTasks(data.items)
      setPagination({ total: data.total, page: data.page, page_size: data.page_size, total_pages: data.total_pages })
    } catch (requestError) { setError(requestError.message) } finally { setTaskLoading(false) }
  }

  useEffect(() => { loadProject() }, [projectId])
  useEffect(() => { if (project) loadTasks(filters) }, [projectId, project, filters])

  const createTask = async (event) => {
    event.preventDefault()
    if (!taskForm.title.trim()) return setError('Task title is required.')
    setError('')
    try {
      await taskApi.create(projectId, {
        title: taskForm.title.trim(),
        description: taskForm.description.trim() || null,
        assignee_id: taskForm.assignee_id ? Number(taskForm.assignee_id) : null,
        priority: taskForm.priority,
        due_date: taskForm.due_date || null,
      })
      setTaskForm({ title: '', description: '', assignee_id: '', priority: 'Medium', due_date: '' })
      await loadTasks({ ...filters, page: 1 })
    } catch (requestError) { setError(requestError.message) }
  }

  const saveTask = async (event) => {
    event.preventDefault()
    setError('')
    try {
      await taskApi.update(editingTask.id, {
        title: editingTask.title.trim(),
        description: editingTask.description?.trim() || null,
        assignee_id: editingTask.assignee_id ? Number(editingTask.assignee_id) : null,
        status: editingTask.status,
        priority: editingTask.priority,
        due_date: editingTask.due_date || null,
      })
      setEditingTask(null)
      await loadTasks()
    } catch (requestError) { setError(requestError.message) }
  }

  const deleteTask = async (task) => {
    if (!window.confirm(`Delete “${task.title}”?`)) return
    try { await taskApi.remove(task.id); await loadTasks() } catch (requestError) { setError(requestError.message) }
  }

  const addMember = async (event) => {
    event.preventDefault()
    if (!memberId) return setError('User ID is required.')
    try { await projectApi.addMember(projectId, Number(memberId)); setMemberId(''); await loadProject() } catch (requestError) { setError(requestError.message) }
  }

  const removeMember = async (member) => {
    if (!window.confirm(`Remove ${member.name} from this project?`)) return
    try { await projectApi.removeMember(projectId, member.user_id); await loadProject(); await loadTasks() } catch (requestError) { setError(requestError.message) }
  }

  if (loading) return <main className="content"><Loading /></main>
  if (!project) return <main className="content"><ErrorMessage error={error} onRetry={loadProject} /></main>

  const isOwner = project.owner_id === user?.id

  return (
    <main className="content">
      <div className="page-header">
        <div><button type="button" className="back-link" onClick={() => navigate('/projects')}>← Projects</button><p className="eyebrow">Project</p><h1>{project.name}</h1><p className="muted">{project.description || 'No description'}</p></div>
      </div>
      <ErrorMessage error={error} onRetry={() => { loadProject(); loadTasks() }} />

      {isOwner && (
        <section className="panel members-panel">
          <div className="panel-header"><h2>Members</h2></div>
          <div className="member-list">
            {project.members.map((member) => (
              <div className="member-row" key={member.id}><span><strong>{member.name}</strong><small>{member.email}</small></span>{member.user_id !== project.owner_id && <button type="button" className="button button-danger-ghost" onClick={() => removeMember(member)}>Remove</button>}</div>
            ))}
          </div>
          <form className="inline-form" onSubmit={addMember}><input type="number" min="1" placeholder="User ID" value={memberId} onChange={(event) => setMemberId(event.target.value)} /><button className="button button-primary" type="submit">Add member</button></form>
        </section>
      )}

      <section className="panel task-create-panel">
        <h2>Create task</h2>
        <form className="task-form" onSubmit={createTask}>
          <label>Title<input value={taskForm.title} onChange={(event) => setTaskForm({ ...taskForm, title: event.target.value })} maxLength={200} /></label>
          <label>Description<textarea value={taskForm.description} onChange={(event) => setTaskForm({ ...taskForm, description: event.target.value })} /></label>
          <label>Assignee<select value={taskForm.assignee_id} onChange={(event) => setTaskForm({ ...taskForm, assignee_id: event.target.value })}><option value="">Unassigned</option>{project.members.map((member) => <option key={member.user_id} value={member.user_id}>{member.name}</option>)}</select></label>
          <label>Priority<select value={taskForm.priority} onChange={(event) => setTaskForm({ ...taskForm, priority: event.target.value })}>{PRIORITY_OPTIONS.map((value) => <option key={value}>{value}</option>)}</select></label>
          <label>Due date<input type="datetime-local" value={taskForm.due_date} onChange={(event) => setTaskForm({ ...taskForm, due_date: event.target.value })} /></label>
          <button className="button button-primary task-submit" type="submit">Create task</button>
        </form>
      </section>

      <section className="panel task-list-panel">
        <div className="panel-header"><h2>Tasks</h2><span className="muted">{pagination.total} total</span></div>
        <div className="filters">
          <input placeholder="Search title or description" value={filters.search} onChange={(event) => setFilters({ ...filters, search: event.target.value, page: 1 })} />
          <select value={filters.status} onChange={(event) => setFilters({ ...filters, status: event.target.value, page: 1 })}><option value="">All statuses</option>{STATUS_OPTIONS.map((value) => <option key={value}>{value}</option>)}</select>
          <select value={filters.priority} onChange={(event) => setFilters({ ...filters, priority: event.target.value, page: 1 })}><option value="">All priorities</option>{PRIORITY_OPTIONS.map((value) => <option key={value}>{value}</option>)}</select>
        </div>
        {taskLoading ? <Loading /> : tasks.length === 0 ? <div className="empty-state">No tasks match these filters.</div> : (
          <div className="task-list">
            {tasks.map((task) => (
              <article className="task-row" key={task.id}>
                {editingTask?.id === task.id ? (
                  <form className="task-edit" onSubmit={saveTask}>
                    <label>Title<input value={editingTask.title} onChange={(event) => setEditingTask({ ...editingTask, title: event.target.value })} /></label>
                    <label>Description<textarea value={editingTask.description || ''} onChange={(event) => setEditingTask({ ...editingTask, description: event.target.value })} /></label>
                    <label>Assignee<select value={editingTask.assignee_id || ''} onChange={(event) => setEditingTask({ ...editingTask, assignee_id: event.target.value ? Number(event.target.value) : null })}><option value="">Unassigned</option>{project.members.map((member) => <option key={member.user_id} value={member.user_id}>{member.name}</option>)}</select></label>
                    <label>Status<select value={editingTask.status} onChange={(event) => setEditingTask({ ...editingTask, status: event.target.value })}>{STATUS_OPTIONS.map((value) => <option key={value}>{value}</option>)}</select></label>
                    <label>Priority<select value={editingTask.priority} onChange={(event) => setEditingTask({ ...editingTask, priority: event.target.value })}>{PRIORITY_OPTIONS.map((value) => <option key={value}>{value}</option>)}</select></label>
                    <div className="form-actions"><button type="button" className="button button-ghost" onClick={() => setEditingTask(null)}>Cancel</button><button className="button button-primary" type="submit">Save</button></div>
                  </form>
                ) : (
                  <>
                    <div className="task-main"><h3>{task.title}</h3><p>{task.description || 'No description'}</p></div>
                    <div className="task-meta"><StatusBadge status={task.status} /><PriorityBadge priority={task.priority} /></div>
                    <div className="task-actions"><button type="button" className="button button-ghost" onClick={() => setEditingTask(task)}>Edit</button>{isOwner && task.status === 'Todo' && <button type="button" className="button button-danger-ghost" onClick={() => deleteTask(task)}>Delete</button>}</div>
                  </>
                )}
              </article>
            ))}
          </div>
        )}
        {pagination.total_pages > 1 && (
          <div className="pagination"><button type="button" className="button button-ghost" disabled={filters.page <= 1} onClick={() => setFilters({ ...filters, page: filters.page - 1 })}>Previous</button><span>Page {pagination.page} of {pagination.total_pages}</span><button type="button" className="button button-ghost" disabled={filters.page >= pagination.total_pages} onClick={() => setFilters({ ...filters, page: filters.page + 1 })}>Next</button></div>
        )}
      </section>
    </main>
  )
}

function Shell() {
  const { user, logout } = useAuth()
  const [route, setRoute] = useState(getRoute())

  useEffect(() => {
    const handleHash = () => setRoute(getRoute())
    window.addEventListener('hashchange', handleHash)
    return () => window.removeEventListener('hashchange', handleHash)
  }, [])

  const handleLogout = async () => {
    await logout()
    navigate('/login')
  }

  if (!user) return <AuthScreen />

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <button type="button" className="brand" onClick={() => navigate('/dashboard')}><span className="brand-mark">A</span><span>ARTH</span></button>
        <nav>
          <button type="button" className={route.page === 'dashboard' ? 'nav-item active' : 'nav-item'} onClick={() => navigate('/dashboard')}>Dashboard</button>
          <button type="button" className={route.page === 'projects' ? 'nav-item active' : 'nav-item'} onClick={() => navigate('/projects')}>Projects</button>
        </nav>
        <div className="sidebar-user"><span className="avatar">{user.name?.slice(0, 1).toUpperCase()}</span><span><strong>{user.name}</strong><small>{user.email}</small></span><button type="button" className="logout-button" onClick={handleLogout}>Logout</button></div>
      </aside>
      {route.page === 'projects' && route.id ? <ProjectDetail projectId={route.id} /> : route.page === 'projects' ? <Projects /> : <Dashboard />}
    </div>
  )
}

function App() {
  const { loading } = useAuth()
  if (loading) return <main className="auth-page"><Loading /></main>
  return <Shell />
}

export default function RootApp() {
  return <AuthProvider><App /></AuthProvider>
}
