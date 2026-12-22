import { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useAuth } from '../hooks/useAuth';
import { api } from '../services/api';
import type { AuditLogItem, PostBrief, RoleBrief, UserAdmin } from '../types/api';

export function AdminPage() {
  const { t, i18n } = useTranslation();
  const { hasPermission } = useAuth();
  const canPosts = hasPermission('posts.manage');
  const canUsers = hasPermission('users.manage');
  const canAudit = hasPermission('audit.view');

  const initialTab = canPosts ? 'posts' : canUsers ? 'users' : 'audit';
  const [tab, setTab] = useState<'posts' | 'users' | 'audit'>(initialTab);

  const [posts, setPosts] = useState<PostBrief[]>([]);
  const [roles, setRoles] = useState<RoleBrief[]>([]);
  const [users, setUsers] = useState<UserAdmin[]>([]);
  const [auditLogs, setAuditLogs] = useState<AuditLogItem[]>([]);
  const [error, setError] = useState('');

  // New Post form
  const [postCode, setPostCode] = useState('');
  const [postName, setPostName] = useState('');
  const [officeDesignation, setOfficeDesignation] = useState('');

  // New User form
  const [username, setUsername] = useState('');
  const [email, setEmail] = useState('');
  const [fullName, setFullName] = useState('');
  const [password, setPassword] = useState('');
  const [roleCode, setRoleCode] = useState('duty_officer');
  const [assignedPostIds, setAssignedPostIds] = useState<string[]>([]);
  const [allPostsAccess, setAllPostsAccess] = useState(false);

  const lang = (i18n.language || 'en').slice(0, 2);

  const refreshData = async () => {
    setError('');
    try {
      const p = await api.listPosts(false);
      setPosts(p);
      if (canUsers) {
        const [r, u] = await Promise.all([api.listRoles(), api.listUsers()]);
        setRoles(r);
        setUsers(u);
      }
      if (canAudit) {
        const logs = await api.listAuditLogs();
        setAuditLogs(logs);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Load failed');
    }
  };

  useEffect(() => {
    void refreshData();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleAddPost = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    try {
      await api.createPost({
        code: postCode,
        name: postName,
        office_designation: officeDesignation || 'IPF - HQ',
        is_active: true,
      });
      setPostCode('');
      setPostName('');
      setOfficeDesignation('');
      await refreshData();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Create post failed');
    }
  };

  const handleAddUser = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    try {
      await api.createUser({
        username,
        email,
        full_name: fullName,
        password,
        can_access_all_posts: allPostsAccess,
        role_codes: [roleCode],
        post_ids: assignedPostIds,
      });
      setUsername('');
      setEmail('');
      setFullName('');
      setPassword('');
      setAssignedPostIds([]);
      setAllPostsAccess(false);
      await refreshData();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Create user failed');
    }
  };

  const toggleUserActive = async (u: UserAdmin) => {
    await api.updateUser(u.id, { is_active: !u.is_active });
    await refreshData();
  };

  const togglePostActive = async (p: PostBrief) => {
    await api.updatePost(p.id, { is_active: !p.is_active });
    await refreshData();
  };

  return (
    <div className="max-w-6xl mx-auto space-y-4">
      <div className="bg-white border border-slate-300 rounded p-4 shadow-xs flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-lg font-bold text-[#123B66]">{t('admin.title')}</h1>
        <div className="flex gap-1.5">
          {canPosts && (
            <button
              type="button"
              onClick={() => setTab('posts')}
              className={`px-3 py-1.5 rounded text-xs font-semibold cursor-pointer ${
                tab === 'posts' ? 'bg-[#123B66] text-white' : 'bg-slate-100 text-slate-800'
              }`}
            >
              {t('admin.postsTab')}
            </button>
          )}
          {canUsers && (
            <button
              type="button"
              onClick={() => setTab('users')}
              className={`px-3 py-1.5 rounded text-xs font-semibold cursor-pointer ${
                tab === 'users' ? 'bg-[#123B66] text-white' : 'bg-slate-100 text-slate-800'
              }`}
            >
              {t('admin.usersTab')}
            </button>
          )}
          {canAudit && (
            <button
              type="button"
              onClick={() => setTab('audit')}
              className={`px-3 py-1.5 rounded text-xs font-semibold cursor-pointer ${
                tab === 'audit' ? 'bg-[#123B66] text-white' : 'bg-slate-100 text-slate-800'
              }`}
            >
              {t('admin.auditTab')}
            </button>
          )}
        </div>
      </div>

      {error && (
        <div className="p-2.5 bg-red-50 border border-red-300 rounded text-xs text-red-800">{error}</div>
      )}

      {tab === 'posts' && canPosts && (
        <div className="bg-white border border-slate-300 rounded p-4 shadow-xs space-y-4">
          <form onSubmit={handleAddPost} className="grid grid-cols-1 md:grid-cols-4 gap-2 items-end">
            <div>
              <label className="block text-[11px] font-semibold mb-1">{t('admin.postCode')}</label>
              <input
                type="text"
                required
                value={postCode}
                onChange={(e) => setPostCode(e.target.value)}
                placeholder="KYN"
                className="w-full px-2.5 py-1.5 border border-slate-400 rounded text-xs"
              />
            </div>
            <div>
              <label className="block text-[11px] font-semibold mb-1">{t('admin.postName')}</label>
              <input
                type="text"
                required
                value={postName}
                onChange={(e) => setPostName(e.target.value)}
                placeholder="KALYAN"
                className="w-full px-2.5 py-1.5 border border-slate-400 rounded text-xs"
              />
            </div>
            <div>
              <label className="block text-[11px] font-semibold mb-1">{t('admin.officeDesignation')}</label>
              <input
                type="text"
                required
                value={officeDesignation}
                onChange={(e) => setOfficeDesignation(e.target.value)}
                placeholder="IPF-KYN - HQ"
                className="w-full px-2.5 py-1.5 border border-slate-400 rounded text-xs"
              />
            </div>
            <button
              type="submit"
              className="px-3 py-1.5 bg-[#C62828] text-white rounded text-xs font-semibold cursor-pointer"
            >
              {t('admin.addPost')}
            </button>
          </form>

          <table className="w-full text-xs border-collapse border border-slate-300">
            <thead>
              <tr className="bg-slate-100">
                <th className="border border-slate-300 px-2.5 py-1.5 text-left">{t('admin.postCode')}</th>
                <th className="border border-slate-300 px-2.5 py-1.5 text-left">{t('admin.postName')}</th>
                <th className="border border-slate-300 px-2.5 py-1.5 text-left">{t('admin.officeDesignation')}</th>
                <th className="border border-slate-300 px-2.5 py-1.5 text-center">{t('past.columns.status')}</th>
                <th className="border border-slate-300 px-2.5 py-1.5 text-center">{t('past.columns.actions')}</th>
              </tr>
            </thead>
            <tbody>
              {posts.map((p) => (
                <tr key={p.id}>
                  <td className="border border-slate-300 px-2.5 py-1.5 font-bold">{p.code}</td>
                  <td className="border border-slate-300 px-2.5 py-1.5">{p.name}</td>
                  <td className="border border-slate-300 px-2.5 py-1.5">{p.office_designation}</td>
                  <td className="border border-slate-300 px-2.5 py-1.5 text-center">
                    {p.is_active ? t('admin.active') : t('admin.inactive')}
                  </td>
                  <td className="border border-slate-300 px-2.5 py-1.5 text-center">
                    <button
                      type="button"
                      onClick={() => void togglePostActive(p)}
                      className="px-2 py-1 border border-slate-400 rounded text-[11px] cursor-pointer"
                    >
                      {p.is_active ? t('admin.deactivate') : t('admin.activate')}
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {tab === 'users' && canUsers && (
        <div className="bg-white border border-slate-300 rounded p-4 shadow-xs space-y-4">
          <form onSubmit={handleAddUser} className="grid grid-cols-1 md:grid-cols-3 gap-3">
            <input
              type="text"
              required
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              placeholder={t('auth.username')}
              className="px-2.5 py-1.5 border border-slate-400 rounded text-xs"
            />
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder={t('admin.email')}
              className="px-2.5 py-1.5 border border-slate-400 rounded text-xs"
            />
            <input
              type="text"
              required
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              placeholder={t('admin.fullName')}
              className="px-2.5 py-1.5 border border-slate-400 rounded text-xs"
            />
            <input
              type="password"
              required
              minLength={10}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder={`${t('auth.password')} (min 10)`}
              className="px-2.5 py-1.5 border border-slate-400 rounded text-xs"
            />
            <select
              value={roleCode}
              onChange={(e) => setRoleCode(e.target.value)}
              className="px-2.5 py-1.5 border border-slate-400 rounded text-xs bg-white"
            >
              {roles.map((r) => (
                <option key={r.id} value={r.code}>
                  {r.name}
                </option>
              ))}
            </select>
            <div className="flex flex-wrap items-center gap-2 text-xs">
              <label className="inline-flex items-center gap-1">
                <input
                  type="checkbox"
                  checked={allPostsAccess}
                  onChange={(e) => setAllPostsAccess(e.target.checked)}
                />
                <span>{t('admin.allPostsAccess')}</span>
              </label>
              {!allPostsAccess &&
                posts.map((p) => (
                  <label key={p.id} className="inline-flex items-center gap-1">
                    <input
                      type="checkbox"
                      checked={assignedPostIds.includes(p.id)}
                      onChange={(e) =>
                        setAssignedPostIds((prev) =>
                          e.target.checked ? [...prev, p.id] : prev.filter((id) => id !== p.id),
                        )
                      }
                    />
                    <span>{p.code}</span>
                  </label>
                ))}
            </div>
            <button
              type="submit"
              className="px-3 py-1.5 bg-[#C62828] text-white rounded text-xs font-semibold cursor-pointer md:col-span-3 w-fit"
            >
              {t('admin.addUser')}
            </button>
          </form>

          <table className="w-full text-xs border-collapse border border-slate-300">
            <thead>
              <tr className="bg-slate-100">
                <th className="border border-slate-300 px-2.5 py-1.5 text-left">{t('auth.username')}</th>
                <th className="border border-slate-300 px-2.5 py-1.5 text-left">{t('admin.fullName')}</th>
                <th className="border border-slate-300 px-2.5 py-1.5 text-left">{t('admin.role')}</th>
                <th className="border border-slate-300 px-2.5 py-1.5 text-left">{t('admin.assignedPosts')}</th>
                <th className="border border-slate-300 px-2.5 py-1.5 text-center">{t('past.columns.status')}</th>
                <th className="border border-slate-300 px-2.5 py-1.5 text-center">{t('past.columns.actions')}</th>
              </tr>
            </thead>
            <tbody>
              {users.map((u) => (
                <tr key={u.id}>
                  <td className="border border-slate-300 px-2.5 py-1.5 font-semibold">{u.username}</td>
                  <td className="border border-slate-300 px-2.5 py-1.5">{u.full_name}</td>
                  <td className="border border-slate-300 px-2.5 py-1.5">
                    {u.roles.map((r) => r.name).join(', ')}
                  </td>
                  <td className="border border-slate-300 px-2.5 py-1.5">
                    {u.can_access_all_posts
                      ? t('admin.allPostsAccess')
                      : u.assigned_posts.map((p) => p.code).join(', ')}
                  </td>
                  <td className="border border-slate-300 px-2.5 py-1.5 text-center">
                    {u.is_active ? t('admin.active') : t('admin.inactive')}
                  </td>
                  <td className="border border-slate-300 px-2.5 py-1.5 text-center">
                    <button
                      type="button"
                      onClick={() => void toggleUserActive(u)}
                      className="px-2 py-1 border border-slate-400 rounded text-[11px] cursor-pointer"
                    >
                      {u.is_active ? t('admin.deactivate') : t('admin.activate')}
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {tab === 'audit' && canAudit && (
        <div className="bg-white border border-slate-300 rounded p-4 shadow-xs overflow-x-auto">
          <table className="w-full text-xs border-collapse border border-slate-300">
            <thead>
              <tr className="bg-slate-100">
                <th className="border border-slate-300 px-2.5 py-1.5 text-left">{t('admin.timestamp')}</th>
                <th className="border border-slate-300 px-2.5 py-1.5 text-left">{t('admin.actor')}</th>
                <th className="border border-slate-300 px-2.5 py-1.5 text-left">{t('past.columns.post')}</th>
                <th className="border border-slate-300 px-2.5 py-1.5 text-left">{t('admin.action')}</th>
                <th className="border border-slate-300 px-2.5 py-1.5 text-left">{t('admin.details')}</th>
              </tr>
            </thead>
            <tbody>
              {auditLogs.map((log) => (
                <tr key={log.id}>
                  <td className="border border-slate-300 px-2.5 py-1.5">
                    {new Date(log.created_at).toLocaleString(lang)}
                  </td>
                  <td className="border border-slate-300 px-2.5 py-1.5 font-semibold">
                    {log.actor_username || '—'}
                  </td>
                  <td className="border border-slate-300 px-2.5 py-1.5">{log.post_code || '—'}</td>
                  <td className="border border-slate-300 px-2.5 py-1.5 font-mono text-[11px]">{log.action}</td>
                  <td className="border border-slate-300 px-2.5 py-1.5 font-mono text-[10px]">
                    {JSON.stringify(log.details_json)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
