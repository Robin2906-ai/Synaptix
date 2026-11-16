import Link from "next/link";

export default function Navbar() {
    return (
        <nav className="border-b border-slate-200 bg-white/95 text-slate-900 backdrop-blur">
            <div className="mx-auto flex max-w-[1540px] items-center justify-between px-5 py-5 lg:px-8">

                {/* LOGO */}

                <Link
                    href="/"
                    className="text-xl font-bold tracking-tight"
                >
                    Tech<span className="text-blue-500">Pulse</span>
                </Link>


                {/* NAVIGATION */}

                <div className="hidden items-center gap-8 text-sm text-slate-500 md:flex">

                    <a
                        href="#top-stories"
                        className="transition hover:text-blue-700"
                    >
                        News
                    </a>

                    <a
                        href="#ai"
                        className="transition hover:text-blue-700"
                    >
                        AI Assistant
                    </a>

                    <a
                        href="#top-stories"
                        className="transition hover:text-blue-700"
                    >
                        Reader
                    </a>

                </div>


                {/* STATUS */}

                <div className="flex items-center gap-2 text-xs text-slate-500">

                    <span className="h-2 w-2 rounded-full bg-green-500" />

                    <span>Database online</span>

                </div>

            </div>
        </nav>
    );
}
