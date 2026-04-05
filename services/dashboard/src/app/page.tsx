export default function Home() {
  return (
    <main className="flex min-h-screen flex-col items-center justify-center p-24">
      <h1 className="text-4xl font-bold text-gray-900 mb-4">Vaya</h1>
      <p className="text-xl text-gray-600">AI Voice Operations Platform</p>
      <div className="mt-8 grid grid-cols-2 gap-4">
        <a href="/supervisor" className="p-6 bg-white rounded-lg shadow hover:shadow-md transition-shadow">
          <h2 className="text-lg font-semibold">Supervisor Dashboard</h2>
          <p className="text-gray-500 mt-1">Monitor live calls and AI performance</p>
        </a>
        <a href="/admin" className="p-6 bg-white rounded-lg shadow hover:shadow-md transition-shadow">
          <h2 className="text-lg font-semibold">Admin Portal</h2>
          <p className="text-gray-500 mt-1">Manage tenants, knowledge base, personas</p>
        </a>
      </div>
    </main>
  );
}
