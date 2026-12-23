export const sections = [
    ["personal-details", "Personal Details", "Taarifa binafsi", [
        ["full_name", "Full name", "Jina kamili"], ["phone_country_code", "Country code", "Msimbo wa nchi"],
        ["phone_number", "Phone number", "Namba ya simu"], ["email", "Email", "Barua pepe"],
        ["gender", "Gender", "Jinsia"], ["marital_status", "Marital status", "Hali ya ndoa"],
        ["date_of_birth", "Date of birth", "Tarehe ya kuzaliwa"], ["birthplace", "Place of birth", "Mahali alipozaliwa"],
    ]],
    ["church-membership", "Church Information", "Usharika wa kanisa", [
        ["church", "Church", "Kanisa"], ["jumuiya", "Community", "Jumuiya"],
        ["bahasha_number", "Bahasha number", "Namba ya bahasha"],
        ["is_baptized", "Baptized", "Ubatizo"], ["baptism_date", "Baptism date", "Tarehe ya ubatizo"],
        ["is_confirmed", "Confirmed", "Kipaimara"], ["confirmation_date", "Confirmation date", "Tarehe ya kipaimara"],
        ["volunteer_interest", "Interested in volunteering?", "Angependa kujitolea?"],
        ["volunteer_groups", "Volunteer in", "Vikundi vya kujitolea"],
        ["church_groups", "Church groups", "Vikundi vya kanisa"], ["demographics", "Demographics", "Taarifa za kijamii"],
    ]],
    ["education-work", "Education and Work", "Elimu na kazi", [
        ["education", "Education", "Elimu"], ["occupation", "Occupation", "Kazi au shughuli"],
        ["workplace", "Workplace", "Mahali pa kazi"], ["professional_skills", "Skills or profession", "Ujuzi au fani"],
    ]],
    ["residence", "Residence", "Mahali anapoishi", [
        ["residence_area", "Area", "Eneo"], ["residence_neighborhood", "Neighborhood", "Mtaa"],
        ["residence_directions", "Directions", "Maelekezo ya kufika"], ["residence_street", "Street", "Barabara"],
        ["residence_house_number", "House number", "Namba ya nyumba"],
        ["participates_online_only", "Online participation only", "Anashiriki mtandaoni tu"],
    ]],
    ["login-account", "Login Details", "Akaunti ya kuingia", [
        ["username", "Username", "Jina la mtumiaji"], ["password", "Temporary password", "Nenosiri la muda"],
        ["approval_status", "Approval status", "Hali ya idhini"], ["is_active", "Active member account", "Akaunti inayotumika"],
    ]],
];

export const csvDescriptions = {
    full_name: "Member's complete name",
    phone_number: "International or Tanzanian local number",
    bahasha_number: "Unique contribution envelope number",
    email: "Valid email address",
    church_code: "Active church code; a selected or assigned church is inherited",
    jumuiya: "Existing active Jumuiya name",
    gender: "Male or Female",
    marital_status: "Single, Married, Separated, Divorced, or Widowed",
    demographics: "Free-text member classification",
    approval_status: "Approved, Pending, or Rejected; defaults to Approved",
    is_active: "Yes or No; defaults to Yes",
};
