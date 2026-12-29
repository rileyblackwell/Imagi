from datetime import timedelta
from django.contrib.auth import get_user_model
from django.utils import timezone
from apps.Imagi.ProjectManager.models import Project
from apps.Imagi.Build.models import AgentConversation as C, AgentMessage as M, AgentCheckIn
u=get_user_model().objects.get(username='devuser')
for n,d in [('Ticker Insights','A stock tracker for everyday investors, with a watchlist and weekly summaries.'),('Trailhead','Find and save hiking trails near you.'),('Fade & Co Barbershop','A booking site for a neighborhood barbershop.')]:
    p=Project.objects.create(user=u,name=n,description=d,is_initialized=True,generation_status='completed')
print('slug',p.slug)
m='gpt-6-luna'
lead=C.objects.create(user=u,model_name=m,provider='openai',project_id=p.id,kind='lead',title='Coordinator')
kids=[]
for t,s in [('Build the booking page','accepted'),('Add opening hours to the footer','accepted'),('Connect the contact form','failed'),('Design the price list','input')]:
    kids.append(C.objects.create(user=u,model_name=m,provider='openai',project_id=p.id,kind='task',parent=lead,title=t,review_status=s,goal=t+'.',overview='Visitors will see this on the site as soon as it lands.'))
M.objects.create(conversation=lead,role='user',content='Make a booking site for Fade & Co, with a price list and opening hours. Keep it dark and simple.')
M.objects.create(conversation=lead,role='assistant',content='I split that into four jobs and started them side by side.',metadata={'dispatched_tasks':[{'conversation_id':k.id,'title':k.title} for k in kids]})
M.objects.create(conversation=lead,role='user',content='Can the booking button be bigger on phones?')
M.objects.create(conversation=lead,role='assistant',content='Yes. The booking button now fills the width of the screen on phones.')
for k in kids:
    M.objects.create(conversation=k,role='user',content='Please '+k.title.lower()+'.')
    M.objects.create(conversation=k,role='assistant',content='Working on it now.')
AgentCheckIn.objects.create(user=u,project_id=p.id,conversation=kids[3],lead=lead,kind='question',body='Should the price list show kids’ cuts on their own line?',details={'options':['Yes','No, keep one list']})
open('/tmp/slug','w').write(p.slug)
open('/tmp/pid','w').write(str(p.id))
