/* ==========================================================================
   Workforce Wellbeing – roles, regions and demo personas
   Shared by the launcher (index.html) and the dashboard (staff_wellness.html).

   IMPORTANT: roles here change what the page shows by applying locked Qlik
   selections. That is persona switching for demonstrations, not security.
   To restrict data for real, use section access in the Qlik app.
   ========================================================================== */
window.WB_ROLES = {
  // Regions are built from the County field. Control rooms and 111 centres
  // carry the county they sit in, so they follow the same split.
  regions: {
    north: { label: "North", counties: ["Oxfordshire", "Buckinghamshire", "Berkshire"] },
    south: { label: "South", counties: ["Hampshire"] }
  },

  roles: {
    exec:  { label: "Executive",         scope: "All areas and service lines" },
    ops:   { label: "Operations Head",   scope: "One region" },
    tl:    { label: "Team Leader",       scope: "Their own teams" },
    staff: { label: "Staff member",      scope: "Their own wellbeing only" }
  },

  // Team leaders offered on the launcher (names must match the Team Leader field)
  teamLeaders: [
    { name: "Megan Baker",   note: "Northern EOC – Green and White Watch (999)" },
    { name: "Isla Turner",   note: "Northern EOC – Blue Watch (999)" },
    { name: "Thomas Lewis",  note: "Hampshire Station 03 – crews" },
    { name: "Rob King",      note: "Oxfordshire Station 02 – crews" },
    { name: "Fiona Brown",   note: "NHS 111 Centre North – Team 07" },
    { name: "Aisha Clarke",  note: "NHS 111 Centre South – Team 03" }
  ],

  // Individual staff offered on the launcher (IDs must match the Staff ID field)
  staff: [
    { id: "S001248", name: "Steve Young",  note: "Dispatcher, Northern EOC – red for weeks" },
    { id: "S002642", name: "Ben Davies",   note: "NHS 111 health advisor – in and out of red" },
    { id: "S000998", name: "Samuel Jones", note: "Emergency crews – red six days running" },
    { id: "S000827", name: "Ben Davies",   note: "Paramedic – currently green" }
  ]
};
