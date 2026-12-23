export const EDUCATION_STEP = 2;
export const RESIDENCE_STEP = 3;

const field = (name, label, sw, extra = {}) => ({ name, label, sw, type: "text", ...extra });

export const STEPS = [
    {
        title: "Taarifa Binafsi", titleLang: "sw",
        intro: "Tell us who you are.", introSw: "Tuambie wewe ni nani.",
        fields: [
            field("full_name", "Full name", "Jina kamili", { placeholder: "e.g. Neema John Mushi", wide: true }),
            field("date_of_birth", "Date of birth", "Tarehe ya kuzaliwa", { type: "date" }),
            field("birthplace", "Place of birth", "Mahali ulipozaliwa", { placeholder: "e.g. Moshi" }),
            field("gender", "Gender", "Jinsia"),
            field("marital_status", "Marital status", "Hali ya ndoa", { wide: true }),
            field("profile_picture", "Member photo", "Picha ya msharika", { type: "file", wide: true }),
        ],
    },
    {
        title: "Church information", sw: "Taarifa za kanisa",
        intro: "Where you worship and your sacraments.", introSw: "Unaposali na sakramenti zako.",
        fields: [
            field("church", "Church", "Kanisa", { wide: true }),
            field("jumuiya", "Jumuiya", "Jumuiya", { wide: true }),
            field("is_baptized", "Baptized", "Ubatizo", { wide: true }),
            field("baptism_date", "Baptism date", "Tarehe ya ubatizo", { type: "date", condition: "is_baptized" }),
            field("is_confirmed", "Confirmed", "Kipaimara", { wide: true }),
            field("confirmation_date", "Confirmation date", "Tarehe ya kipaimara", { type: "date", condition: "is_confirmed" }),
            field("volunteer_interest", "Interested in volunteering?", "Ungependa kujitolea kanisani?", { wide: true }),
            field("volunteer_groups", "Which groups would you like to volunteer in?", "Ungependa kujitolea kwenye vikundi gani?", {
                type: "volunteering", wide: true, condition: "volunteer_interest",
            }),
            field("participates_online_only", "I participate online only", "Ninashiriki mtandaoni tu", { type: "checkbox", wide: true }),
        ],
    },
    {
        title: "Education & work", sw: "Elimu na kazi",
        intro: "Helps the church know how members can serve.", introSw: "Husaidia kanisa kujua jinsi washarika wanavyoweza kuhudumu.",
        fields: [
            field("education", "Highest education", "Kiwango cha elimu", { type: "education", wide: true }),
            field("occupation", "Occupation", "Kazi au shughuli", { placeholder: "e.g. Teacher, Farmer, Nurse" }),
            field("workplace", "Workplace", "Mahali pa kazi", { placeholder: "e.g. Muhimbili Hospital, self-employed" }),
            field("professional_skills", "Skills you could share", "Ujuzi au fani", { type: "skills", wide: true }),
        ],
    },
    {
        title: "Residence & contact", sw: "Makazi na mawasiliano",
        intro: "How the church can reach you.", introSw: "Jinsi kanisa linavyoweza kukufikia.",
        fields: [
            field("phone_country_code", "Country code", "Msimbo wa nchi"),
            field("phone_number", "Phone number", "Namba ya simu", { type: "tel", placeholder: "e.g. 712 345 678" }),
            field("email", "Email", "Barua pepe", { type: "email", placeholder: "name@example.com", wide: true }),
            field("residence_area", "Area", "Eneo", { placeholder: "e.g. Sinza" }),
            field("residence_neighborhood", "Neighborhood", "Mtaa", { placeholder: "e.g. Mori" }),
            field("residence_directions", "Directions", "Maelekezo ya kufika", {
                type: "textarea", wide: true, placeholder: "e.g. near the primary school / karibu na shule ya msingi",
            }),
        ],
    },
    {
        title: "Login details", sw: "Taarifa za kuingia",
        intro: "You will use these to sign in.", introSw: "Utatumia hivi kuingia.",
        fields: [
            field("username", "Username", "Jina la mtumiaji", { placeholder: "e.g. neema.mushi", wide: true }),
            field("password", "Password", "Nenosiri", { type: "password" }),
            field("password_confirmation", "Confirm password", "Thibitisha nenosiri", { type: "password" }),
        ],
    },
];

export const ADDRESS_FIELDS = [
    field("residence_street", "Street", "Barabara"),
    field("residence_house_number", "House number", "Namba ya nyumba"),
];

export const SKILLS = [
    ["Music", "Muziki"], ["Teaching", "Kufundisha"], ["Accounting", "Uhasibu"],
    ["Health care", "Afya"], ["IT", "Teknolojia"], ["Construction", "Ujenzi"],
    ["Media", "Habari"], ["Cooking", "Mapishi"],
];

export function stepFieldNames(index) {
    const extra = index === RESIDENCE_STEP ? ADDRESS_FIELDS : [];
    return STEPS[index].fields.concat(extra).map(({ name }) => name);
}

export function isOptionalStep(step, config) {
    return step.fields.every(({ name }) => !config.fields[name]?.required);
}
