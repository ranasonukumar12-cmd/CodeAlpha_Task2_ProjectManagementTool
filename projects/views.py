from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib import messages
from django.http import JsonResponse
from .models import Project, Board, Task, TaskComment

@login_required
def dashboard(request):
    projects = Project.objects.filter(members=request.user) | Project.objects.filter(owner=request.user)
    projects = projects.distinct()
    my_tasks = Task.objects.filter(assigned_to=request.user).select_related('board__project')[:10]
    return render(request, 'projects/dashboard.html', {'projects': projects, 'my_tasks': my_tasks})

@login_required
def create_project(request):
    if request.method == 'POST':
        name = request.POST.get('name', '').strip()
        description = request.POST.get('description', '').strip()
        if name:
            project = Project.objects.create(name=name, description=description, owner=request.user)
            project.members.add(request.user)
            Board.objects.create(project=project, name='To Do', order=0)
            Board.objects.create(project=project, name='In Progress', order=1)
            Board.objects.create(project=project, name='Done', order=2)
            messages.success(request, f'Project "{name}" created!')
            return redirect('project_detail', project_id=project.id)
    return render(request, 'projects/create_project.html')

@login_required
def project_detail(request, project_id):
    project = get_object_or_404(Project, id=project_id)
    if request.user not in project.members.all() and project.owner != request.user:
        messages.error(request, 'Access denied.')
        return redirect('dashboard')
    boards = project.boards.prefetch_related('tasks__assigned_to', 'tasks__comments')
    all_users = User.objects.exclude(id__in=project.members.values_list('id', flat=True))
    return render(request, 'projects/project_detail.html', {
        'project': project, 'boards': boards, 'all_users': all_users
    })

@login_required
def add_member(request, project_id):
    project = get_object_or_404(Project, id=project_id, owner=request.user)
    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        try:
            user = User.objects.get(username=username)
            project.members.add(user)
            messages.success(request, f'{username} added to project.')
        except User.DoesNotExist:
            messages.error(request, f'User "{username}" not found.')
    return redirect('project_detail', project_id=project_id)

@login_required
def create_task(request, project_id):
    project = get_object_or_404(Project, id=project_id)
    if request.method == 'POST':
        board_id = request.POST.get('board_id')
        title = request.POST.get('title', '').strip()
        description = request.POST.get('description', '').strip()
        priority = request.POST.get('priority', 'medium')
        due_date = request.POST.get('due_date') or None
        assigned_to_id = request.POST.get('assigned_to') or None
        board = get_object_or_404(Board, id=board_id, project=project)
        assigned_user = None
        if assigned_to_id:
            try:
                assigned_user = User.objects.get(id=assigned_to_id)
            except User.DoesNotExist:
                pass
        if title:
            Task.objects.create(
                board=board, title=title, description=description,
                priority=priority, due_date=due_date,
                assigned_to=assigned_user, created_by=request.user
            )
            messages.success(request, f'Task "{title}" created!')
    return redirect('project_detail', project_id=project_id)

@login_required
def task_detail(request, task_id):
    task = get_object_or_404(Task, id=task_id)
    project = task.board.project
    if request.method == 'POST':
        content = request.POST.get('content', '').strip()
        if content:
            TaskComment.objects.create(task=task, author=request.user, content=content)
            messages.success(request, 'Comment added.')
        return redirect('task_detail', task_id=task_id)
    boards = project.boards.all()
    members = project.members.all()
    return render(request, 'projects/task_detail.html', {'task': task, 'project': project, 'boards': boards, 'members': members})

@login_required
def move_task(request, task_id):
    task = get_object_or_404(Task, id=task_id)
    if request.method == 'POST':
        board_id = request.POST.get('board_id')
        board = get_object_or_404(Board, id=board_id, project=task.board.project)
        task.board = board
        task.save()
        if request.headers.get('x-requested-with') == 'XMLHttpRequest':
            return JsonResponse({'success': True})
    return redirect('project_detail', project_id=task.board.project.id)

@login_required
def delete_task(request, task_id):
    task = get_object_or_404(Task, id=task_id)
    project_id = task.board.project.id
    if task.created_by == request.user or task.board.project.owner == request.user:
        task.delete()
        messages.success(request, 'Task deleted.')
    return redirect('project_detail', project_id=project_id)
