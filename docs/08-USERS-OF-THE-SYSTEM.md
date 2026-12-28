# 8. Users of the System

## 8.1 Roles

The database has three roles: `owner`, `finder` and `admin`. A person chooses owner or finder at registration. **Both kinds of member can submit lost and found reports.** What a member may do on a match depends on which side of it they reported. In this section, "owner side" means the lost reporter and "finder side" the found reporter.

## 8.2 Permissions Matrix

| Action | Guest | Owner side | Finder side | Admin |
|---|:-:|:-:|:-:|:-:|
| View recent found items | Yes | Yes | Yes | Yes |
| Submit reports | No | Yes | Yes | No |
| See own matches | No | Yes | Yes | No |
| Verify ownership | No | Yes | No | No |
| Chat after unlock | No | Yes | Yes | No |
| Choose meetup point | No | Yes | Yes | No |
| Record reward | No | Yes | No | No |
| Confirm receipt | No | Yes | No | No |
| Claim cashback | No | No | Yes | No |
| Pay or decline cashback | No | Yes | No | No |
| Review failed claims | No | No | No | Yes |
| Suspend users, close reports | No | No | No | Yes |
| View audit log | No | No | No | Yes |

## 8.3 Skill Level and Typical Use

| User | Skill needed | Typical use |
|---|---|---|
| Owner | Basic web use | Reports once, returns when a match alert appears |
| Finder | Basic web use and, for cashback, UPI | Reports once, replies in chat, hands over the item |
| Administrator | Comfortable with dashboards | Checks flagged claims and the audit log |
