import type { MapGeoPin } from "../../components/GeoTargetingMap";

export type CampaignGoalKey = "WHATSAPP" | "LEADS" | "ENGAGEMENT" | "AWARENESS" | "REACH" | "TRAFFIC";
export type GeoScope = "LOCAL" | "NATIONAL" | "INTERNATIONAL";

export interface GoalOption {
  key: CampaignGoalKey;
  icon: string;
  title: string;
  subtitle: string;
  metaLabel: string;
}

export const GOAL_OPTIONS: GoalOption[] = [
  {
    key: "WHATSAPP",
    icon: "💬",
    title: "Mensajes por WhatsApp",
    subtitle: "Ideal para agendar citas y cerrar ventas por chat",
    metaLabel: "Interacción · WhatsApp",
  },
  {
    key: "LEADS",
    icon: "🎯",
    title: "Clientes potenciales",
    subtitle: "Captura datos de interesados listos para comprar",
    metaLabel: "Generación de Leads",
  },
  {
    key: "ENGAGEMENT",
    icon: "🔥",
    title: "Interacción",
    subtitle: "Más mensajes, comentarios y reacciones en tus anuncios",
    metaLabel: "Interacción Meta",
  },
  {
    key: "AWARENESS",
    icon: "📣",
    title: "Reconocimiento",
    subtitle: "Posiciona tu marca y haz que te recuerden en tu zona",
    metaLabel: "Reconocimiento de marca",
  },
  {
    key: "REACH",
    icon: "📡",
    title: "Alcance máximo",
    subtitle: "Muestra tu anuncio al mayor número de personas posible",
    metaLabel: "Alcance masivo",
  },
  {
    key: "TRAFFIC",
    icon: "🛍️",
    title: "Tráfico / Ventas web",
    subtitle: "Lleva visitas calificadas a tu sitio o tienda en línea",
    metaLabel: "Tráfico y Conversiones",
  },
];

export interface SectorPreset {
  key: string;
  label: string;
  icon: string;
  ageMin: number;
  ageMax: number;
  genders: number[]; // [1, 2] Todos | [2] Mujeres | [1] Hombres
  interests: string[];
  recommendedGoal: CampaignGoalKey;
  estimatedReachPerUsd: number;
  estimatedCplUsd: number;
}

export const SECTOR_PRESETS: SectorPreset[] = [
  {
    key: "traumatología",
    label: "Médico / Traumatología y Ortopedia",
    icon: "🦴",
    ageMin: 28,
    ageMax: 65,
    genders: [1, 2],
    interests: ["Salud y bienestar", "Deportes y running", "Fisioterapia", "Cuidado articular", "Seguros de gastos médicos"],
    recommendedGoal: "WHATSAPP",
    estimatedReachPerUsd: 260,
    estimatedCplUsd: 4.5,
  },
  {
    key: "odontología",
    label: "Clínica Dental / Odontología",
    icon: "🦷",
    ageMin: 22,
    ageMax: 60,
    genders: [1, 2],
    interests: ["Estética dental", "Ortodoncia", "Salud familiar", "Cuidado personal", "Clínicas dentales"],
    recommendedGoal: "WHATSAPP",
    estimatedReachPerUsd: 290,
    estimatedCplUsd: 3.8,
  },
  {
    key: "dermatología",
    label: "Dermatología y Estética",
    icon: "✨",
    ageMin: 23,
    ageMax: 55,
    genders: [2],
    interests: ["Cuidado de la piel", "Skincare", "Medicina estética", "Belleza y bienestar", "Dermatología"],
    recommendedGoal: "WHATSAPP",
    estimatedReachPerUsd: 300,
    estimatedCplUsd: 4.2,
  },
  {
    key: "medicina_general",
    label: "Salud / Especialidades Médicas",
    icon: "🩺",
    ageMin: 25,
    ageMax: 65,
    genders: [1, 2],
    interests: ["Salud preventiva", "Bienestar familiar", "Nutrición", "Servicios médicos", "Vida saludable"],
    recommendedGoal: "WHATSAPP",
    estimatedReachPerUsd: 280,
    estimatedCplUsd: 4.0,
  },
  {
    key: "spa",
    label: "Spa, Belleza y Bienestar",
    icon: "💆",
    ageMin: 22,
    ageMax: 55,
    genders: [2],
    interests: ["Spa y relajación", "Masajes terapéuticos", "Bienestar", "Cuidado facial", "Estilo de vida saludable"],
    recommendedGoal: "WHATSAPP",
    estimatedReachPerUsd: 340,
    estimatedCplUsd: 3.2,
  },
  {
    key: "real_estate",
    label: "Inmobiliaria y Bienes Raíces",
    icon: "🏡",
    ageMin: 18,
    ageMax: 65,
    genders: [1, 2],
    interests: ["Bienes raíces", "Inversión inmobiliaria", "Vivienda residencial", "Arquitectura"],
    recommendedGoal: "LEADS",
    estimatedReachPerUsd: 240,
    estimatedCplUsd: 6.5,
  },
  {
    key: "ecommerce",
    label: "Tienda Online / Ecommerce",
    icon: "🛒",
    ageMin: 20,
    ageMax: 50,
    genders: [1, 2],
    interests: ["Compras en línea", "Compradores activos", "Moda y estilo de vida", "Ofertas online"],
    recommendedGoal: "TRAFFIC",
    estimatedReachPerUsd: 360,
    estimatedCplUsd: 3.0,
  },
  {
    key: "general",
    label: "Restaurantes, Servicios y Comercio Local",
    icon: "🏪",
    ageMin: 21,
    ageMax: 60,
    genders: [1, 2],
    interests: ["Comercio local", "Gastronomía y entretenimiento", "Promociones locales", "Servicios profesionales"],
    recommendedGoal: "WHATSAPP",
    estimatedReachPerUsd: 380,
    estimatedCplUsd: 2.8,
  },
];

export const QUICK_COUNTRIES: MapGeoPin[] = [
  { id: "c_MX", name: "México", label: "México", kind: "country", country_code: "MX", latitude: 23.6345, longitude: -102.5528, radius_km: 280 },
  { id: "c_US", name: "Estados Unidos", label: "Estados Unidos", kind: "country", country_code: "US", latitude: 39.8283, longitude: -98.5795, radius_km: 280 },
  { id: "c_CO", name: "Colombia", label: "Colombia", kind: "country", country_code: "CO", latitude: 4.5709, longitude: -74.2973, radius_km: 280 },
  { id: "c_ES", name: "España", label: "España", kind: "country", country_code: "ES", latitude: 40.4637, longitude: -3.7492, radius_km: 280 },
  { id: "c_CL", name: "Chile", label: "Chile", kind: "country", country_code: "CL", latitude: -35.6751, longitude: -71.543, radius_km: 280 },
  { id: "c_AR", name: "Argentina", label: "Argentina", kind: "country", country_code: "AR", latitude: -38.4161, longitude: -63.6167, radius_km: 280 },
  { id: "c_PE", name: "Perú", label: "Perú", kind: "country", country_code: "PE", latitude: -9.19, longitude: -75.0152, radius_km: 280 },
  { id: "c_CA", name: "Canadá", label: "Canadá", kind: "country", country_code: "CA", latitude: 56.1304, longitude: -106.3468, radius_km: 280 },
];

export const QUICK_LOCAL_CITIES: MapGeoPin[] = [
  { id: "m_mzt", name: "Mazatlán", label: "Mazatlán, Sinaloa", kind: "city", country_code: "MX", latitude: 23.2494, longitude: -106.4111, radius_km: 20, city_key: "1535012" },
  { id: "m_gdl", name: "Guadalajara", label: "Guadalajara, Jalisco", kind: "city", country_code: "MX", latitude: 20.6597, longitude: -103.3496, radius_km: 20 },
  { id: "m_cdmx", name: "Ciudad de México", label: "Ciudad de México, CDMX", kind: "city", country_code: "MX", latitude: 19.4326, longitude: -99.1332, radius_km: 20 },
  { id: "m_mty", name: "Monterrey", label: "Monterrey, Nuevo León", kind: "city", country_code: "MX", latitude: 25.6866, longitude: -100.3161, radius_km: 20 },
  { id: "m_cul", name: "Culiacán", label: "Culiacán, Sinaloa", kind: "city", country_code: "MX", latitude: 24.8091, longitude: -107.394, radius_km: 20 },
  { id: "m_cun", name: "Cancún", label: "Cancún, Quintana Roo", kind: "city", country_code: "MX", latitude: 21.1619, longitude: -86.8515, radius_km: 20 },
];

export function getSectorPreset(key?: string | null): SectorPreset {
  const norm = (key ?? "").toLowerCase();
  return (
    SECTOR_PRESETS.find((s) => s.key === norm) ??
    SECTOR_PRESETS.find((s) => norm.includes(s.key.slice(0, 5))) ??
    SECTOR_PRESETS[0]
  );
}
