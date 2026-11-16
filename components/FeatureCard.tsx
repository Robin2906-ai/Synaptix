interface FeatureCardProps {
    icon: string;
    title: string;
    description: string;
}

export default function FeatureCard({
    icon,
    title,
    description,
}: FeatureCardProps) {
    return (
        <div className="group rounded-2xl border border-slate-800 bg-slate-900/70 p-6 transition duration-300 hover:-translate-y-1 hover:border-slate-700 hover:bg-slate-900">

            <div className="mb-5 flex h-11 w-11 items-center justify-center rounded-xl bg-slate-800 text-xl">
                {icon}
            </div>

            <h3 className="text-lg font-semibold text-white">
                {title}
            </h3>

            <p className="mt-3 text-sm leading-7 text-slate-400">
                {description}
            </p>

        </div>
    );
}